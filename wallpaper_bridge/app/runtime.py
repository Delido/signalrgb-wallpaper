"""BridgeRuntime: owns the event loop and wires all parts together."""

from __future__ import annotations

import asyncio
import copy
import threading
import time
from pathlib import Path

from .automation import CycleScheduler, HotkeyListener, ProfileWatcher
from .broadcaster import Broadcaster
from .config import config_path
from .env import UDP_HOST, UDP_PORT, WS_HOST, WS_PORT, psutil
from .glimmer import GlimmerPoller
from .library import _candidate_documents_dirs
from .mqtt_bridge import MqttBridge, _redact_mqtt
from .openrgb_io import (
    OpenRgbInputManager,
    OpenRgbOutputManager,
    OpenRgbSdkServerManager,
)
from .plugins import PluginRegistry
from .release_notes import _release_notes_for
from .sacn_io import SacnInputManager, SacnOutputManager
from .schema import DEFAULT_SCREEN_SETTINGS, SECTION_KEYS
from .screen_ops import ScreenOps
from .sensors import HwMonPoller, NowPlayingPoller, SysStatsPoller
from .settings_ops import SettingsOps
from .signalrgb_sensors import (
    SIGNALRGB_SENSOR_PAUSE_GRACE_S,
    SensorSources,
    SignalRgbWebPipePoller,
    _is_signalrgb_process,
    _resolve_auto_sensor,
)
from .sources import SourceManager, UdpReceiver
from .version import (
    APP_VERSION,
    ENABLE_NOWPLAYING,
    MIN_WALLPAPER_VERSION,
    WALLPAPER_VERSION,
)
from .win_state import (
    FullscreenWatcher,
    _fullscreen_on_any_monitor,
    autostart_enabled,
    autostart_supported,
)


class BridgeRuntime(ScreenOps, SettingsOps):
    """Lives in a daemon thread, owns the asyncio loop and the broadcaster."""

    def __init__(self, config: dict, config_lock: threading.Lock):
        self.config = config
        self.config_lock = config_lock
        self.loop: asyncio.AbstractEventLoop | None = None
        self.broadcaster: Broadcaster | None = None
        self._ready = threading.Event()
        # _paused is the fullscreen-watcher-driven flag; _manual_paused
        # is the tray's explicit Pause toggle. Effective pause (frame
        # drop + the wallpaper-page PAUSED badge) is the OR of both —
        # see _is_paused(). v1.2.3.
        self._paused = False
        self._manual_paused = False
        # v2.5.1: tracked separately from _paused. See the watcher's
        # docstring — this one never affects whether frames flow, it
        # only tells the wallpaper page not to accuse SignalRGB of
        # having stopped when a fullscreen app is the actual reason.
        self._fullscreen_anywhere = False
        self.fullscreen_watcher = FullscreenWatcher(
            on_state_change=self._on_fullscreen_state,
            is_enabled=self._is_fullscreen_pause_enabled,
            on_anywhere_change=self._on_fullscreen_anywhere,
        )
        # v1.2.1: tray-app reference, set by main() after both the
        # bridge runtime and the tray app exist. Used by the
        # Configurator's `system-action` WS commands to invoke the
        # same handlers the tray's Advanced submenu used to call.
        # None-safe — every callsite null-checks before dispatching.
        self.tray = None

    def placed_widget_types(self) -> set:
        """Set of widget-type strings currently placed across all
        screens. Used by the poller idle-gate so a poller only ticks
        when a widget that consumes its data is actually placed
        somewhere. CPython dict-iteration on `self.config` is atomic
        for snapshot purposes — we deliberately skip `config_lock`
        here because the callable fires every second from background
        threads and a stale read just costs one wasted (or skipped)
        poll which the next second corrects."""
        out = set()
        try:
            for s in (self.config.get("screens", {}) or {}).values():
                if not isinstance(s, dict):
                    continue
                for w in (s.get("widgets", []) or []):
                    if isinstance(w, dict):
                        t = w.get("type")
                        if isinstance(t, str):
                            out.add(t)
        except Exception:
            pass
        return out

    def _poller_gate(self, *widget_types: str):
        """Returns a callable that returns True iff at least one
        wallpaper page is connected AND at least one of the given
        widget types is placed on some screen. Used to drive the
        NowPlaying / HwMon / SysStats pollers — they each run at
        1 Hz, so the closure has to be cheap. Closes over self for
        a fresh snapshot on every call. Fails open on exception so
        a bug here can never silently disable a feature."""
        needed = set(widget_types)
        def gate() -> bool:
            try:
                if not self.broadcaster.has_any_clients():
                    return False
                return bool(needed & self.placed_widget_types())
            except Exception:
                return True
        return gate

    def _signalrgb_sensor_mode(self) -> str:
        return str(self.config.get("signalrgbSensorMode") or "single")

    def _signalrgb_wanted_paths(self) -> set:
        """SignalRGB sensor paths the placed hardware-sensor widgets show:
        picked paths as stored, auto roles resolved exactly like the
        wallpaper page does (_resolve_auto_sensor)."""
        paths, roles = set(), set()
        for s in (self.config.get("screens", {}) or {}).values():
            if not isinstance(s, dict):
                continue
            for w in (s.get("widgets", []) or []):
                if not isinstance(w, dict) or w.get("type") != "hardware-sensor":
                    continue
                o = w.get("options") or {}
                p = str(o.get("sensorPath") or "")
                if p:
                    if p.startswith("SignalRGB / "):
                        paths.add(p)
                elif o.get("sensorAuto"):
                    roles.add(str(o.get("sensorAuto")))
        if roles:
            src = getattr(self, "sensor_sources", None)
            snap = src.get_snapshot() if src is not None else {}
            for r in roles:
                rp = _resolve_auto_sensor(r, snap)
                if rp.startswith("SignalRGB / "):
                    paths.add(rp)
        return paths

    def _paused_for(self, seconds: float):
        """Returns a callable that is True once the wallpaper has been
        paused (fullscreen or manual) for `seconds` without a break.
        The grace period keeps a quick alt-tab from costing SignalRGB a
        ~9 MB re-init on every switch."""
        since = [None]
        def check() -> bool:
            if not self._is_paused():
                since[0] = None
                return False
            now = time.monotonic()
            if since[0] is None:
                since[0] = now
            return now - since[0] >= seconds
        return check

    def _get_settings(self, screen: int) -> dict:
        with self.config_lock:
            return dict(self.config["screens"].get(str(screen), DEFAULT_SCREEN_SETTINGS))

    def _get_screen_count(self) -> int:
        with self.config_lock:
            return int(self.config.get("screenCount", 1))

    def _is_paused(self) -> bool:
        # Effective pause = fullscreen-induced OR manual tray toggle.
        return self._paused or self._manual_paused

    def set_manual_pause(self, paused: bool):
        """Tray Pause/Resume entry. Independent of the fullscreen
        watcher — a manual pause holds even when no fullscreen app is
        foreground, and a manual resume doesn't override an active
        fullscreen pause (the watcher's flag stays set until the app
        leaves foreground)."""
        self._manual_paused = bool(paused)
        if self.broadcaster:
            self.broadcaster.push_pause_threadsafe(self._is_paused())

    def is_manual_paused(self) -> bool:
        return self._manual_paused

    def _is_fullscreen_pause_enabled(self) -> bool:
        with self.config_lock:
            return bool(self.config.get("fullscreenPause", True))

    def _get_bridge_state(self) -> dict:
        """Snapshot of bridge-scoped (non-per-screen) toggles the
        Configurator's System section binds to. Cheap — just a few
        dict lookups under the config lock.

        v1.5.0-beta: also echoes the nested config blocks the new
        per-screen sources + sACN output UI bind to. Deep-copied so
        the Configurator can mutate its local copy freely. (Caught
        as a v1.4.0-beta regression — the OpenRGB sub-section never
        reflected the persisted host/port because this method only
        returned the four flat toggles.)"""
        with self.config_lock:
            return {
                "fullscreenPause":      bool(self.config.get("fullscreenPause", True)),
                "updateCheckEnabled":   bool(self.config.get("updateCheckEnabled", True)),
                "allowBetas":           bool(self.config.get("allowBetas", False)),
                "presetHotkeysEnabled": bool(self.config.get("presetHotkeysEnabled", False)),
                # v2.4.4-beta.19: the stored preference ("auto"/"en"/"de"),
                # not the resolved language. The picker has to show what
                # the user chose — echoing current_lang() would turn
                # "Automatic" into "German" the moment it round-trips.
                "language":             str(self.config.get("language") or "auto"),
                # v2.6.1: live registry state, not a config field.
                "autostart":            autostart_enabled(),
                "signalrgbSensorMode":  str(self.config.get("signalrgbSensorMode") or "single"),
                "glowCoalesce":         self.config.get("glowCoalesce", True) is not False,
                # Which keys "Apply to all screens" copies, per card.
                "sectionKeys":          SECTION_KEYS,
                "autostartSupported":   autostart_supported(),
                "openrgbOutput": copy.deepcopy(self.config.get("openrgbOutput") or {}),
                # v1.6.2-beta: SDK-server config block surfaced to the
                # Configurator so the Integrations card can render the
                # toggle + port + matrix dims out of the same shape.
                "openrgbSdkServer": copy.deepcopy(
                    self.config.get("openrgbSdkServer") or {}),
                "sources":       copy.deepcopy(self.config.get("sources") or {}),
                "sacnOutput":    copy.deepcopy(self.config.get("sacnOutput") or {}),
                # v1.5.0-beta: MQTT bridge config + the REST API token.
                # Password sanitised so a Configurator screenshot
                # doesn't accidentally leak the broker creds.
                "mqttBridge":    _redact_mqtt(self.config.get("mqttBridge") or {}),
                "apiToken":      str(self.config.get("apiToken") or ""),
                # v2.3.1: app version + cached release-notes for the
                # auto-popup "What's new" modal. lastSeenAppVersion
                # round-trips so the Configurator can compare against
                # APP_VERSION and decide whether to fire the modal.
                "appVersion":           APP_VERSION,
                "lastSeenAppVersion":   str(self.config.get("lastSeenAppVersion", "")),
                "releaseNotes":         _release_notes_for(APP_VERSION),
                "releaseNotesUrl":      ("https://github.com/Delido/signalrgb-wallpaper/"
                                          "releases/tag/v" + APP_VERSION),
                "changelogUrl":         ("https://github.com/Delido/signalrgb-wallpaper/"
                                          "blob/main/CHANGELOG.md"),
            }

    def _on_fullscreen_state(self, paused: bool):
        # Called from the watcher thread when fullscreen-active flips.
        # Push the COMBINED state so a manual pause isn't cleared when
        # a fullscreen app leaves the foreground.
        self._paused = bool(paused)
        if self.broadcaster:
            self.broadcaster.push_pause_threadsafe(self._is_paused())

    def _on_fullscreen_anywhere(self, active: bool):
        """Watcher thread: a fullscreen app appeared on / left some
        monitor. Pushed to the wallpaper pages so the "SignalRGB isn't
        sending anything" card can stay quiet, and cached for /health
        so the Configurator does not have to enumerate windows itself.

        Deliberately does NOT touch _paused: frames keep flowing and
        the page keeps rendering exactly as before."""
        self._fullscreen_anywhere = bool(active)
        if self.broadcaster:
            self.broadcaster.push_fullscreen_threadsafe(bool(active))

    def push_settings(self, screen: int, settings: dict):
        if self.broadcaster:
            self.broadcaster.push_settings_threadsafe(screen, settings)

    def get_health_status(self) -> dict:
        """Snapshot of "is the install actually working?" signals for
        the tray's System-status dialog. Cheap to compute — meant to
        be called on-demand from the dialog open path."""
        # SignalRGB plugin file. Windows redirects the Documents folder
        # to OneDrive on a lot of installs, so `Path.home() / "Documents"`
        # is *not* where Inno Setup's {userdocs} actually put the
        # plugin. Walk a list of candidate roots (registry Personal,
        # OneDrive paths, plain Documents) and pick the first one that
        # has the file — fall back to the registry-preferred path for
        # the "Open plugins folder" button when nothing matches.
        plugin_rel = Path("WhirlwindFX") / "Plugins" / "SignalRGB_Desktop_Wallpaper.js"
        candidate_roots = _candidate_documents_dirs()
        plugin_path = None
        for root in candidate_roots:
            fp = root / plugin_rel
            if fp.is_file():
                plugin_path = fp
                break
        if plugin_path is None and candidate_roots:
            plugin_path = candidate_roots[0] / plugin_rel
        plugin_present = bool(plugin_path and plugin_path.is_file())

        # SignalRGB.exe / SignalRgb / SignalRGBLauncher running.
        signalrgb_running = False
        try:
            for p in psutil.process_iter(["name"]):
                if _is_signalrgb_process(p.info.get("name")):
                    signalrgb_running = True
                    break
        except Exception:
            pass

        # Wallpaper pages connected via WS (one per active monitor).
        # `client_roles` distinguishes the Configurator's own WS from
        # actual wallpaper pages — without it, the user sees their own
        # open Configurator tab counted, which is misleading.
        pages_connected = 0
        if self.broadcaster:
            try:
                roles = getattr(self.broadcaster, "client_roles", {}) or {}
                if roles:
                    pages_connected = sum(
                        1 for r in roles.values() if r == "wallpaper")
                else:
                    pages_connected = sum(
                        len(s) for s in self.broadcaster.clients_by_screen.values())
            except Exception:
                pass

        # LHM only matters if at least one Hardware Sensor widget exists.
        lhm_widget_present = False
        with self.config_lock:
            for s in self.config.get("screens", {}).values():
                if not isinstance(s, dict):
                    continue
                for w in s.get("widgets", []):
                    if isinstance(w, dict) and w.get("type") == "hardware-sensor":
                        lhm_widget_present = True
                        break
                if lhm_widget_present:
                    break
        sig_state, sig_count, sig_version = "idle", 0, ""
        sig_mode, sig_fallback = "", ""
        sig = getattr(self, "signalrgb_sensors", None)
        if sig is not None:
            try:
                st = sig.get_status()
                sig_state = st.get("state", "idle")
                sig_count = int(st.get("sensorCount") or 0)
                sig_version = st.get("version") or ""
                sig_mode = st.get("mode") or ""
                sig_fallback = st.get("fallback") or ""
            except Exception:
                pass
        lhm_online = False
        lhm_count = 0
        if self.hwmon is not None:
            try:
                snap = self.hwmon.get_snapshot()
                if isinstance(snap, dict):
                    lhm_count = len(snap)
                    lhm_online = lhm_count > 0
            except Exception:
                pass

        # v2.4.11: the two setup steps nothing automates and nothing
        # used to detect — and between them the most common way a
        # correct-looking install still shows a black screen.
        #
        #   frames_arriving  the user installed everything but never
        #                    dragged the "Desktop Wallpaper" device onto
        #                    the SignalRGB canvas. The WS is up, so the
        #                    wallpaper's standby card stays hidden and
        #                    the screen is simply black with no clue.
        #   pages_per_screen the wallpaper was never assigned to a
        #                    monitor in Lively / WE. `pages_connected`
        #                    existed but only as a total, which cannot
        #                    say WHICH screen is missing one.
        #
        # get_measured_fps() already exists for the Configurator's
        # frame-rate readout; this just asks it the health question.
        screen_count = 1
        try:
            screen_count = max(1, int(self._get_screen_count()))
        except Exception:
            pass
        # v2.4.4-beta.26: count wallpaper pages, not every client.
        #
        # This counted the whole clients_by_screen set, so an open
        # Configurator counted as a wallpaper page on whichever screen
        # it was connected to. On a two-screen setup that reads as
        # [2, 1] — screen 1 inflated by the Configurator, screen 2
        # showing its single real page — and any screen whose wallpaper
        # had not connected yet was masked on one side while being
        # reported on the other. pages_connected already filtered by
        # role; this did not.
        roles = {}
        if self.broadcaster:
            roles = getattr(self.broadcaster, "client_roles", {}) or {}
        pages_per_screen = []
        fps_per_screen = []
        for i in range(screen_count):
            n = 0
            if self.broadcaster:
                try:
                    clients = self.broadcaster.clients_by_screen.get(i, ()) or ()
                    if roles:
                        n = sum(1 for c in clients
                                if roles.get(c, "wallpaper") == "wallpaper")
                    else:
                        # No role table (older client, or nothing has
                        # registered yet) — fall back to the raw count
                        # rather than reporting zero pages everywhere.
                        n = len(clients)
                except Exception:
                    pass
            pages_per_screen.append(n)
            f = 0.0
            try:
                prov = getattr(self.broadcaster, "udp_provider", None) if self.broadcaster else None
                if prov:
                    f = float(prov.get_measured_fps(i))
            except Exception:
                pass
            fps_per_screen.append(round(f, 1))
        frames_arriving = any(f > 0 for f in fps_per_screen)
        # Both speak the same UDP format. Glimmer stops while SignalRGB
        # runs and says so, so its own status decides.
        gl_poller = getattr(self, "glimmer", None)
        gl = gl_poller.get_status() if gl_poller is not None else {}
        colour_sender = ""
        if frames_arriving:
            if gl.get("running") and gl.get("status") == "on":
                colour_sender = "glimmer"
            elif signalrgb_running:
                colour_sender = "signalrgb"

        # v2.4.4-beta.24: whether the fullscreen watcher currently has
        # the wallpaper paused.
        #
        # Lively drops the wallpaper page while a fullscreen app is in
        # the foreground, so pages_per_screen goes to zero and the
        # "assigned" setup step read that as "no wallpaper is running on
        # at least one screen" — a red banner on a perfectly configured
        # install, every time a game was open. Reported as "das kommt
        # auch wenn alles eingerichtet ist, aber auf ein Screen eine
        # Fullscreen Anwendung aktiv ist, so das es pausiert ist".
        paused = False
        try:
            if self.broadcaster is not None:
                paused = bool(self.broadcaster.get_paused())
        except Exception:
            pass

        # v2.4.4-beta.27: reported separately from `paused` because it
        # answers a different question. `paused` is "is the bridge
        # throttling?"; this is "could a screen be legitimately without
        # a page right now?". Lively closes the wallpaper on whichever
        # monitor a fullscreen app occupies, focused or not.
        #
        # v2.5.1: read live rather than from the watcher's cached
        # `_fullscreen_anywhere`. /health is polled by an open
        # Configurator at most every few seconds, so the enumeration
        # cost is irrelevant, and a live reading stays correct even if
        # the watcher thread died. The wallpaper page gets the cached
        # value instead, because it has no way to enumerate windows.
        fullscreen_anywhere = False
        try:
            fullscreen_anywhere = _fullscreen_on_any_monitor()
        except Exception:
            pass

        # v2.5.0: what the connected pages actually report, so the
        # Configurator can mention an out-of-date bundle in a place the
        # user can dismiss — the wallpaper itself no longer says
        # anything unless the bundle is below MIN_WALLPAPER_VERSION.
        pages_wallpaper_versions = []
        if self.broadcaster:
            try:
                seen = getattr(self.broadcaster, "client_wallpaper_versions", {}) or {}
                vroles = getattr(self.broadcaster, "client_roles", {}) or {}
                # A preview always runs the bridge's own bundle, so it
                # would hide an outdated Lively/WE bundle.
                pages_wallpaper_versions = sorted(
                    {str(v) for w, v in seen.items()
                     if v and str(v) != "dev" and vroles.get(w) != "preview"})
            except Exception:
                pass

        return {
            # v2.5.0: both numbers, so the Configurator can show them
            # together. They are allowed to drift on purpose now, which
            # makes "which am I running?" a real question — and the
            # tray's About dialog was the only place either appeared.
            "app_version":           APP_VERSION,
            "wallpaper_version":     WALLPAPER_VERSION,
            "wallpaper_version_min": MIN_WALLPAPER_VERSION,
            "pages_wallpaper_versions": pages_wallpaper_versions,
            "fullscreen_anywhere": fullscreen_anywhere,
            "plugin_present":    plugin_present,
            "plugin_path":       str(plugin_path) if plugin_path else "",
            "plugin_dir":        str(plugin_path.parent) if plugin_path else "",
            "signalrgb_running": signalrgb_running,
            "glimmer_running":   bool(gl.get("running")),
            "glimmer_version":   gl.get("version") or "",
            # "on" | "off" | "waiting" | "blocked", or empty
            "glimmer_status":    gl.get("status") or "",
            "glimmer_sensors_count": int(gl.get("sensorCount") or 0),
            "colour_sender":     colour_sender,
            "paused":            paused,
            "pages_connected":   pages_connected,
            "screen_count":      screen_count,
            "pages_per_screen":  pages_per_screen,
            "fps_per_screen":    fps_per_screen,
            "frames_arriving":   frames_arriving,
            "lhm_widget_present": lhm_widget_present,
            "lhm_online":        lhm_online,
            "lhm_count":         lhm_count,
            # v2.6.0: SignalRGB's own sensor interface. `state` is the
            # probed capability (see SignalRgbWebPipePoller), never a
            # version comparison; the version is display-only.
            "signalrgb_sensors_state": sig_state,
            "signalrgb_sensors_count": sig_count,
            # v2.7.0-beta.7: the mode actually running ("single" | "full")
            # and why single fell back to full, if it did.
            "signalrgb_sensors_mode": sig_mode,
            "signalrgb_sensors_fallback": sig_fallback,
            "signalrgb_version":       sig_version,
        }

    def update_viewport(self, screen: int, w, h) -> dict | None:
        """Stash the wallpaper page's actual viewport size so the configurator
        can scale its layout preview to the real monitor. Skipped silently
        when the size already matches the persisted value so a stable
        connection doesn't write the config file every reconnect."""
        try:
            w = int(w)
            h = int(h)
        except (TypeError, ValueError):
            return None
        if w <= 0 or h <= 0:
            return None
        with self.config_lock:
            s = self.config["screens"].get(str(screen))
            if s is None:
                return None
            if s.get("viewportW") == w and s.get("viewportH") == h:
                return None
        def mutate(s):
            s["viewportW"] = w
            s["viewportH"] = h
        snap = self._mutate_screen(screen, mutate)
        if snap is not None:
            self.push_settings(screen, snap)
            print(f"[viewport] screen={screen} {w}x{h}")
        return snap

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="bridge-asyncio").start()
        self._ready.wait()
        # Watcher runs on its own daemon thread; needs the asyncio loop
        # ready first so push_pause_threadsafe has a target.
        self.fullscreen_watcher.start()

    def _run(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.loop = loop
        self.broadcaster = Broadcaster(
            loop,
            self._get_settings,
            self._get_screen_count,
            self._update_background,
            self._is_paused,
            self._on_widget_command,
            self._get_bridge_state,
            get_fullscreen_anywhere=lambda: self._fullscreen_anywhere,
        )
        self.broadcaster.coalesce_small_changes = \
            self.config.get("glowCoalesce", True) is not False
        # System-stats poller pushes 1 Hz snapshots over the WS once the
        # broadcaster is up. No-op if psutil wasn't bundled into this build.
        # The HwMon poller starts even when LHM isn't running — it'll just
        # report `online: false` until the user starts LibreHardwareMonitor
        # with its Remote Web Server enabled.
        # v1.2.10: HwMon LHM poll only fires when a hardware-sensor
        # widget is placed somewhere. The Configurator's
        # /hwmon/sensors picker still works — when the user opens
        # the picker without a sensor widget placed we either
        # serve a stale snapshot (last successful poll) or "no
        # sensors". A "place a hardware-sensor widget first" UX
        # nudge would be nicer but is out of scope for the leak
        # hardening pass.
        self.hwmon = HwMonPoller(should_poll=self._poller_gate("hardware-sensor"))
        self.hwmon.start()
        # Let the broadcaster's /hwmon/sensors HTTP handler reach the
        # poller's snapshot + status. Set here rather than via __init__
        # so the broadcaster doesn't need to know about hwmon at all if
        # the user is on a build without it.
        # v2.6.0: SignalRGB's own sensors (WebPipe) next to LHM. Same
        # gate: it only connects while a hardware-sensor widget is placed;
        # the picker triggers a one-shot probe through probe_if_stale().
        self.signalrgb_sensors = SignalRgbWebPipePoller(
            should_poll=self._poller_gate("hardware-sensor"),
            suspend=self._paused_for(SIGNALRGB_SENSOR_PAUSE_GRACE_S),
            mode=self._signalrgb_sensor_mode,
            wanted=self._signalrgb_wanted_paths)
        self.signalrgb_sensors.start()
        self.glimmer = GlimmerPoller(should_poll=self._poller_gate("hardware-sensor"))
        self.glimmer.start()
        self.sensor_sources = SensorSources(self.hwmon, self.signalrgb_sensors, self.glimmer)
        self.broadcaster.hwmon_provider = self.sensor_sources
        # Expose the runtime so /backup and /restore HTTP handlers can
        # call back into config + persistence without needing the
        # methods passed individually through the constructor.
        self.broadcaster.bridge_runtime = self
        # Wallpaper-shuffle poller — wakes every 30 s and cycles each
        # screen whose `cycle.enabled` is true past its `intervalMin`.
        self.cycle_scheduler = CycleScheduler(self)
        self.cycle_scheduler.start()
        # Global Ctrl+Shift+1..4 → apply preset slot N on every screen.
        # Off by default; tray toggle flips it on. Stays in this attr
        # even when disabled so the toggle path is symmetrical.
        self.hotkey_listener = HotkeyListener(self)
        with self.config_lock:
            if bool(self.config.get("presetHotkeysEnabled", False)):
                self.hotkey_listener.start()
        # Per-app / per-game profiles — foreground-window watcher.
        # Runs unconditionally; the cost is one syscall per second and
        # the rules list defaults to empty so it's a no-op until the
        # user adds some.
        self.profile_watcher = ProfileWatcher(self)
        self.profile_watcher.start()
        # Windows SMTC poller — drains the "now playing" media session
        # so the now-playing widget can render whatever the user has
        # active (Spotify, Groove, browser HTML5 audio, etc.). No-op
        # when the winrt-Windows.Media.Control package isn't bundled.
        # v1.2.9-beta: hard-disable path. Skip *every* SMTC touchpoint
        # — no NowPlayingPoller instance, no winrt import, no thread,
        # no IPC. SysStatsPoller's `nowplaying=` is left None so its
        # 1 Hz JSON push omits the nowPlaying field entirely.
        if ENABLE_NOWPLAYING:
            # v1.2.10: SMTC poll only when a now-playing widget is
            # placed. With no such widget the entire
            # Bridge → NPSMSvc → Spotify → DWM → WebView2 cascade
            # the user observed in v1.2.6 stays cold even with the
            # wallpaper page running.
            self.nowplaying = NowPlayingPoller(should_poll=self._poller_gate("now-playing"))
            self.nowplaying.start()
        else:
            self.nowplaying = None
            print("[nowplaying] disabled by ENABLE_NOWPLAYING=False")
        # v1.2.10: SysStats is the carrier for hwmon + nowplaying
        # payloads as well as its own CPU/RAM/network samples, so
        # its gate is the union of every widget that reads any of
        # those fields. With none of them placed the bridge is
        # truly idle: no psutil collect, no WS push, no JSON encode.
        self.sysstats = SysStatsPoller(self.broadcaster,
                                       hwmon=self.sensor_sources,
                                       nowplaying=self.nowplaying,
                                       should_poll=self._poller_gate(
                                           "cpu-meter", "ram-meter",
                                           "hardware-sensor", "now-playing"))
        self.sysstats.start()
        # v1.4.0-beta: OpenRGB output channel. Default disabled; the
        # manager idles when its config flag is off, so wiring it up
        # unconditionally has zero cost for users who never opt in.
        # When enabled, the broadcaster's frame tap feeds averaged
        # RGB into the worker thread which pushes via the SDK.
        # v1.5.0-beta REST API: attach the runtime so /api/v1/* routes
        # can reach apply_preset / set_manual_pause / etc. without
        # threading new callbacks through Broadcaster.__init__.
        self.broadcaster.bridge_runtime = self
        self.openrgb = OpenRgbOutputManager(self)
        self.broadcaster.add_frame_tap(self.openrgb.on_frame)
        # /openrgb/status reaches the manager through the broadcaster
        # attribute the HTTP handler already has in scope. Mirrors the
        # hwmon_provider / udp_provider attachment pattern.
        self.broadcaster.openrgb_provider = self.openrgb
        self.openrgb.start()
        # v1.5.0-beta: per-screen source routing + the three new
        # input/output channels. SourceManager is constructed first
        # because the UdpReceiver inside _serve() needs it. The input
        # managers + sACN output emitter pull config from the bridge
        # directly so a runtime config change is picked up within one
        # poll interval — no explicit reload kick needed.
        self.source_mgr = SourceManager(self, self.broadcaster)
        self.broadcaster.source_provider = self.source_mgr
        self.openrgb_in = OpenRgbInputManager(self, self.source_mgr)
        self.broadcaster.openrgb_input_provider = self.openrgb_in
        self.openrgb_in.start()
        # v1.6.2-beta: OpenRGB-SDK *server* — exposes the bridge to
        # OpenRGB GUI / SDK clients as virtual matrix devices, one
        # per screen. Off until config.openrgbSdkServer.enabled is
        # flipped on in the Configurator's Integrations tab.
        self.openrgb_sdk = OpenRgbSdkServerManager(self)
        self.broadcaster.openrgb_sdk_provider = self.openrgb_sdk
        self.openrgb_sdk.start()
        self.sacn_in = SacnInputManager(self, self.source_mgr)
        self.broadcaster.sacn_input_provider = self.sacn_in
        self.sacn_in.start()
        self.sacn_out = SacnOutputManager(self)
        self.broadcaster.add_frame_tap(self.sacn_out.on_frame)
        self.broadcaster.sacn_output_provider = self.sacn_out
        self.sacn_out.start()
        # v1.5.0-beta MQTT bridge: same frame-tap-as-input pattern as
        # OpenRGB / sACN output, plus a publisher thread for slower
        # state topics (preset, pause, background). Stays idle until
        # mqttBridge.enabled is flipped on in the config.
        self.mqtt = MqttBridge(self)
        self.broadcaster.add_frame_tap(self.mqtt.on_frame)
        self.broadcaster.mqtt_provider = self.mqtt
        self.mqtt.start()
        # v1.5.0-beta plugin registry. Stateless except for the
        # scanned catalogue — rescan on demand via the Configurator
        # or by hitting /plugins. Stays alive even when no plugins
        # are installed so the API surface is consistent.
        self.plugin_registry = PluginRegistry()
        self.broadcaster.plugin_registry = self.plugin_registry
        self.broadcaster.plugin_provider = self.plugin_registry
        try:
            loop.run_until_complete(self._serve())
        except Exception as e:
            print(f"[bridge] crashed: {e}")
        finally:
            loop.close()

    async def _serve(self):
        ws_server = await asyncio.start_server(self.broadcaster.handle_client, WS_HOST, WS_PORT)
        udp_transport, udp_protocol = await self.loop.create_datagram_endpoint(
            lambda: UdpReceiver(self.broadcaster, self.source_mgr, self.loop),
            local_addr=(UDP_HOST, UDP_PORT),
        )
        # v1.2.12: hand the UdpReceiver to the broadcaster so /config
        # responses can include the per-screen measured plugin send
        # rate. The receiver tracks one 1 s sliding window per screen.
        self.broadcaster.udp_provider = udp_protocol
        # Keep a ref to the UdpReceiver so the heartbeat below can
        # read its partials count for diagnostics.
        self._udp_protocol = udp_protocol
        # v1.2.13: validate that every provider attribute the broadcaster
        # advertises is actually wired. These get attached one-by-one
        # from various startup paths (hwmon_provider from HwMonPoller
        # init, udp_provider above, …); a missed wiring used to fall
        # through silently — the picker just showed an empty list. Now
        # the bridge prints a loud `[init]` warning so a maintainer
        # spots the regression while developing.
        _expected_providers = ("hwmon_provider", "udp_provider")
        for attr in _expected_providers:
            if not getattr(self.broadcaster, attr, None):
                print(f"[init] WARNING broadcaster.{attr} is not wired — "
                      f"the dependent endpoint will return empty data")
        print("SignalRGB Wallpaper bridge — multi-screen + tray")
        print(f"  UDP listener: udp://{UDP_HOST}:{UDP_PORT}  (plugin -> bridge)")
        print(f"  WS server:    ws://{WS_HOST}:{WS_PORT}/?screen=N")
        print(f"  HTTP images:  http://{WS_HOST}:{WS_PORT}/image?path=<absolute path>")
        print(f"  Config:       {config_path()}")
        # v1.2.7: heap-fragmentation heartbeat. CPython's pymalloc
        # holds onto arenas allocated under bursty workloads even
        # after objects are freed; without a periodic forced GC the
        # process RSS drifts up over a multi-hour session driven by
        # 60 Hz × N_screens UDP frame churn even when our reachable
        # set stays bounded. A gc.collect() every 60 s nudges
        # generation-2 GC to release empty arenas back to the OS,
        # and a single log line surfaces the trend so the next
        # diagnostic export captures the curve.
        self.loop.create_task(self._diag_heartbeat())
        # v2.4.1: WS keepalive. Pings every client every 20 s and reaps
        # the ones that stopped answering — the server half of the
        # sleep/resume fix for the stuck "bridge offline" card (#2).
        self.loop.create_task(self.broadcaster._keepalive_loop())
        self._ready.set()
        async with ws_server:
            await ws_server.serve_forever()

    async def _diag_heartbeat(self):
        import gc
        try:
            import psutil  # type: ignore
            _proc = psutil.Process()
        except Exception:
            _proc = None
        # gc every 60 s; log line every 5 min so logs stay readable.
        tick = 0
        # v2.4.3: sleep/resume marker. Each iteration should take ~60 s
        # of wall-clock; if far more elapsed, the machine was suspended
        # in between. Windows does broadcast WM_POWERBROADCAST, but
        # catching it needs a message pump on a window handle, and this
        # loop already runs on the right cadence to spot the gap for
        # free. The marker anchors everything else in the log: issue #2
        # was a sleep/resume bug whose diagnosis started with "which of
        # these lines are from after the resume?", and nothing in the
        # log answered that.
        _last_wall = time.time()
        _RESUME_GAP_S = 120.0     # 2x the tick — well clear of scheduling jitter
        while True:
            try:
                await asyncio.sleep(60)
                now_wall = time.time()
                gap = now_wall - _last_wall
                _last_wall = now_wall
                if gap > _RESUME_GAP_S:
                    mins = int(gap // 60)
                    hrs, mins = divmod(mins, 60)
                    span = f"{hrs}h{mins:02d}m" if hrs else f"{mins}m"
                    try:
                        n_now = sum(len(s) for s in self.broadcaster.clients_by_screen.values())
                    except Exception:
                        n_now = -1
                    print(f"[power] resume detected — {span} gap "
                          f"(suspended or clock jump); clients={n_now}")
                gc.collect()
                tick += 1
                if tick % 5 == 0:
                    try:
                        rss_mb = (_proc.memory_info().rss / (1024 * 1024)) if _proc else 0.0
                    except Exception:
                        rss_mb = 0.0
                    try:
                        n_clients = sum(len(s) for s in self.broadcaster.clients_by_screen.values())
                    except Exception:
                        n_clients = 0
                    try:
                        n_tasks = sum(1 for t in asyncio.all_tasks(self.loop) if not t.done())
                    except Exception:
                        n_tasks = 0
                    try:
                        n_partials = len(getattr(self._udp_protocol, "partials", {}) or {})
                    except Exception:
                        n_partials = 0
                    print(f"[diag] rss={rss_mb:.1f}MB tasks={n_tasks} "
                          f"clients={n_clients} partials={n_partials}")
            except asyncio.CancelledError:
                return
            except Exception as e:
                print(f"[diag] heartbeat error: {e}")
