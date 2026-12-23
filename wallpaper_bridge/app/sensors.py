"""Pollers for LibreHardwareMonitor, system stats and now-playing."""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
import urllib.error
import urllib.request

from .env import _HAS_PSUTIL, psutil


class HwMonPoller:
    """Optionally polls LibreHardwareMonitor's built-in HTTP server
    (default `http://localhost:8085/data.json`) for the full sensor tree
    — CPU / GPU / mainboard temps, fan RPMs, voltages, drive temps and
    power readings that psutil doesn't expose on its own.

    LHM ships with a "Remote Web Server" toggle (Options → Remote Web
    Server) that has to be on for this to work. If the user hasn't
    installed LHM or hasn't enabled the server, we just skip — the rest
    of the sysstats payload still ships, our hardware-sensor widgets
    show `--` placeholders.

    LHM's JSON is a deeply nested {id, Text, Value, Children} tree. We
    flatten it to a `path: value` dict keyed by the slash-separated path
    from the root (e.g. "AMD Ryzen 7 5800X / Temperatures / Core
    (Tctl/Tdie)"), parsing the `Value` field's numeric prefix so the
    wallpaper page can plot it as a sparkline. The original unit
    (°C / RPM / V / W / %) is captured alongside so widgets can label
    correctly without re-guessing.

    License: LibreHardwareMonitor is MPL 2.0 — we don't bundle it, only
    talk to its REST server when the user has it running, so no MPL
    propagation into our MIT distribution.
    """

    DEFAULT_URL = "http://localhost:8085/data.json"
    POLL_INTERVAL_S = 1.0
    REQUEST_TIMEOUT_S = 0.8

    def __init__(self, should_poll=None):
        self._stop = threading.Event()
        self._lock = threading.Lock()
        # v1.2.8: callable()->bool gate. False = skip the HTTP GET to
        # LibreHardwareMonitor; the snapshot from the previous successful
        # poll is kept around for the /hwmon/sensors HTTP endpoint that
        # the Configurator's sensor-picker hits. No-clients means no
        # widget is reading it, so the cost is wasted.
        self._should_poll = should_poll
        # path -> {"value": float, "raw": "45.5 °C", "unit": "°C"}
        self._snapshot: dict[str, dict] = {}
        self._last_ok_ts: float = 0.0
        self._last_error: str = ""
        # Size of the last payload we received from LHM, for the
        # "server reachable but 0 sensors parsed" diagnostic that the
        # Configurator's sensor-picker surfaces in its placeholder
        # option.
        self._last_payload_bytes: int = 0
        # Print a one-time hint when we first see a non-empty payload
        # produce zero sensors — so the bridge log carries a copy of
        # the JSON's root keys for the dev to look at, without
        # spamming the log every poll.
        self._warned_about_empty_parse = False

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="hwmon-poll").start()
        print(f"[hwmon] poller running (target {self.DEFAULT_URL}, "
              f"{self.POLL_INTERVAL_S} Hz). Optional: requires "
              "LibreHardwareMonitor with Remote Web Server enabled.")

    def stop(self):
        self._stop.set()

    def get_snapshot(self) -> dict:
        with self._lock:
            return dict(self._snapshot)

    def get_status(self) -> dict:
        """Tiny status object for the Configurator's 'LHM detected?'
        hint. Reports whether we last reached LHM, how long ago, and a
        sensor count for sanity."""
        with self._lock:
            return {
                "online":     bool(self._last_ok_ts) and
                              (time.time() - self._last_ok_ts) < 5,
                "lastOkTs":   int(self._last_ok_ts * 1000),
                "sensorCount": len(self._snapshot),
                "lastError":  self._last_error,
                "lastPayloadBytes": self._last_payload_bytes,
            }

    def _run(self):
        while not self._stop.is_set():
            # v1.2.8: idle-gate. Skip the HTTP GET when no wallpaper
            # page is connected — the snapshot has no reader.
            try:
                poll = self._should_poll() if self._should_poll else True
            except Exception:
                poll = True
            if not poll:
                if self._stop.wait(self.POLL_INTERVAL_S):
                    return
                continue
            try:
                req = urllib.request.Request(self.DEFAULT_URL,
                                              headers={"User-Agent": "SignalRGBBridge"})
                with urllib.request.urlopen(req, timeout=self.REQUEST_TIMEOUT_S) as resp:
                    payload = resp.read()
                tree = json.loads(payload)
                flat = self._flatten(tree)
                with self._lock:
                    self._snapshot = flat
                    self._last_ok_ts = time.time()
                    self._last_payload_bytes = len(payload)
                    if flat:
                        self._last_error = ""
                    else:
                        # We reached LHM, got a payload, but parsed zero
                        # sensors. Most likely the tree shape is
                        # different from what _flatten walks. Surface it
                        # so the Configurator's sensor-picker tells the
                        # user instead of just listing zero items.
                        self._last_error = "parsed 0 sensors from response"
                        if not self._warned_about_empty_parse:
                            self._warned_about_empty_parse = True
                            try:
                                top_keys = list(tree.keys())[:6]
                                child0 = (tree.get("Children") or [{}])[0]
                                child0_keys = list(child0.keys())[:6]
                                print(f"[hwmon] reachable but parsed 0 sensors from "
                                      f"{len(payload)} B. Root keys: {top_keys}, "
                                      f"first-child keys: {child0_keys}, "
                                      f"first-child Text: {child0.get('Text')!r}")
                            except Exception:
                                print(f"[hwmon] reachable but parsed 0 sensors from "
                                      f"{len(payload)} B (and dumping diagnostics failed)")
            except urllib.error.URLError:
                # Connection refused = LHM server not running. Don't
                # spam the log; just clear the snapshot so widgets show
                # placeholders instead of stale data.
                with self._lock:
                    if self._snapshot:
                        self._snapshot = {}
                    self._last_error = "offline"
            except Exception as e:
                with self._lock:
                    self._last_error = str(e)[:120]
            if self._stop.wait(self.POLL_INTERVAL_S):
                return

    # ── JSON flattening ────────────────────────────────────────────────
    # LHM's tree shape varies by build but the leaves are always
    # nodes with a "Value" string like "45.5 °C" / "1234 RPM" /
    # "0.92 V". The non-leaf wrappers (the outer "Sensor" node, the
    # per-host computer name node, device / category groupings) carry
    # an empty Value (or a non-numeric string like "Min", "Max").
    #
    # Rather than hard-coding the depth we just recurse from the root,
    # treat any node that parses as a number as a sensor, and build
    # paths from one level below the root (so we don't prefix every
    # sensor with "Sensor /"). The "Computer / DESKTOP-…" wrapper
    # stays in the path; with multiple PCs streaming into one LHM
    # instance the per-host prefix is actually useful, and on a
    # single-machine setup it's just one extra segment we accept.
    #
    # Numbers may use comma decimals on de_DE locales — handled by
    # _NUM_RE replacing "," with "." before float().

    _NUM_RE = re.compile(r"^([-+]?\d+(?:[.,]\d+)?)\s*(.*)$")

    @classmethod
    def _flatten(cls, tree: dict) -> dict:
        out: dict[str, dict] = {}
        # Walk every immediate child of the root. The root usually has
        # Text="Sensor"; its children are the per-host computer
        # wrappers. We skip the root's own Text but recurse from one
        # level below so the path doesn't lead with "Sensor / …".
        for child in (tree.get("Children") or []):
            cls._walk(child, [], out)
        return out

    @classmethod
    def _walk(cls, node: dict, path: list, out: dict) -> None:
        text = node.get("Text") or "?"
        new_path = path + [text]
        kids = node.get("Children") or []
        raw_value = node.get("Value")
        # Treat any node whose Value parses as a number as a sensor
        # leaf. Don't return after — wrappers technically CAN carry a
        # Value (LHM sometimes echoes a summary value on a parent) but
        # we still want to walk their children. The full path includes
        # this node's own Text segment because the "Sensor" root is
        # already stripped one level up.
        if raw_value:
            m = cls._NUM_RE.match(str(raw_value).strip())
            if m:
                num_str = m.group(1).replace(",", ".")
                try:
                    val = float(num_str)
                except ValueError:
                    val = None
                unit = m.group(2).strip()
                if val is not None:
                    out[" / ".join(new_path)] = {
                        "value": round(val, 2),
                        "raw":   str(raw_value),
                        "unit":  unit,
                    }
        for kid in kids:
            cls._walk(kid, new_path, out)


class NowPlayingPoller:
    """Watches Windows' SystemMediaTransportControls for the active
    media session and publishes `{title, artist, album, paused,
    position, duration, ts}` so the now-playing widget can render
    whatever's playing. Works with Spotify, Groove, Chrome+YouTube,
    Edge, anything that registers an SMTC session.

    Implementation: a dedicated asyncio loop on a daemon thread polls
    `SMTCManager.request_async() → get_current_session()` every
    second and runs `try_get_media_properties_async()`. The result is
    cached in `_snapshot` and read lock-free by the sysstats poller
    (single-writer / multiple-reader, dict-replace is atomic in
    CPython).

    When the `winrt-Windows.Media.Control` package isn't bundled
    (e.g. dev runs without optional deps), start() prints a notice and
    the snapshot stays empty — sysstats just won't include
    `nowPlaying` and the widget renders its `--` placeholder.
    """

    POLL_INTERVAL_S = 1.0

    def __init__(self, should_poll=None):
        self._stop     = threading.Event()
        self._snapshot: dict = {}
        self._thread: threading.Thread | None = None
        self._available = False
        # v1.2.8: callable()->bool gate. When supplied and returns
        # False we skip the SMTC tick entirely — saves a 1 Hz IPC
        # roundtrip Bridge→NPSMSvc→Spotify (and the DWM/WebView2
        # render cascade that Spotify triggers in response) when no
        # wallpaper page is even connected to consume the snapshot.
        self._should_poll = should_poll
        # v1.2.8: cached SMTCManager singleton. winrt's
        # request_async() advertises returning the same manager each
        # call but the COM ref-counting in winrt-Python isn't always
        # clean on repeated calls, so we resolve it once on the first
        # tick and reuse on every subsequent tick. This is the single
        # biggest source of the NPSMSvc / Spotify / DWM cascade load
        # the user observed when the bridge was under stress.
        self._mgr = None
        try:
            # Detect optional deps once at construction so we don't
            # eat the import cost on every poll if they're missing.
            import winrt.windows.media.control  # noqa: F401
            self._available = True
        except Exception as e:
            print(f"[nowplaying] winrt missing — widget will show n/a ({e})")

    def start(self):
        if not self._available:
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="nowplaying-poll")
        self._thread.start()
        print("[nowplaying] poller running (1 Hz, idle-gated)")

    def stop(self):
        self._stop.set()

    def get_snapshot(self) -> dict:
        # CPython dict-attr read is atomic; no lock needed.
        return self._snapshot

    def _run(self):
        # Dedicated asyncio loop so we can await the SMTC API without
        # nesting on the main bridge loop.
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        except Exception as e:
            print(f"[nowplaying] loop init failed: {e}")
            return
        try:
            while not self._stop.is_set():
                # v1.2.8: idle-gate. If no wallpaper page is connected,
                # skip the SMTC roundtrip — nothing on the receiving
                # end can render the snapshot anyway, and the IPC
                # cascade (NPSMSvc → Spotify → DWM) is the load the
                # user observed building up.
                try:
                    poll = self._should_poll() if self._should_poll else True
                except Exception:
                    poll = True
                if poll:
                    try:
                        snap = loop.run_until_complete(self._tick())
                        if snap is not None:
                            self._snapshot = snap
                    except Exception as e:
                        # Keep going even when SMTC throws — common during
                        # session-switch (track change), the next tick recovers.
                        if not isinstance(e, asyncio.CancelledError):
                            print(f"[nowplaying] tick failed: {e}")
                if self._stop.wait(self.POLL_INTERVAL_S):
                    return
        finally:
            try: loop.close()
            except Exception: pass

    async def _tick(self) -> dict | None:
        if self._mgr is None:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as _Mgr,
            )
            self._mgr = await _Mgr.request_async()
        mgr = self._mgr
        session = mgr.get_current_session()
        if session is None:
            return {}   # no media playing
        try:
            props = await session.try_get_media_properties_async()
        except Exception:
            props = None
        playback = session.get_playback_info()
        timeline = session.get_timeline_properties()
        # PlaybackStatus enum: 0=Closed, 1=Opened, 2=Changing, 3=Stopped,
        # 4=Playing, 5=Paused. We only care "playing now?" — anything
        # other than 4 counts as paused for the widget's pause icon.
        playing = int(getattr(playback, "playback_status", 0)) == 4
        # winrt's timespan exposes total_seconds() in newer builds; on
        # older ones it's a python timedelta. Both have .total_seconds.
        def _secs(x) -> float:
            if x is None:
                return 0.0
            try: return float(x.total_seconds())
            except Exception:
                try: return float(x.duration.total_seconds())
                except Exception: return 0.0
        return {
            "title":    (getattr(props, "title", "") or "") if props else "",
            "artist":   (getattr(props, "artist", "") or "") if props else "",
            "album":    (getattr(props, "album_title", "") or "") if props else "",
            "paused":   (not playing),
            "position": _secs(getattr(timeline, "position", None)),
            "duration": _secs(getattr(timeline, "end_time", None)),
            "ts":       int(time.time() * 1000),
        }


class SysStatsPoller:
    """Polls CPU / RAM / network counters via psutil once per second on its
    own daemon thread and pushes a snapshot through Broadcaster.push_sysstats.
    Disables itself (no-op) when psutil isn't available so the rest of the
    bridge still runs.

    Optionally merges in an `hwmon` dict from a sibling HwMonPoller so
    the wallpaper page sees CPU/GPU temps, fan RPMs and voltages in the
    same payload its existing CPU/RAM widgets already drain."""

    def __init__(self, broadcaster,
                 hwmon: 'HwMonPoller | None' = None,
                 nowplaying: 'NowPlayingPoller | None' = None,
                 should_poll=None):
        self.broadcaster = broadcaster
        self.hwmon = hwmon
        self.nowplaying = nowplaying
        # v1.2.10: callable()->bool gate. False = skip the psutil
        # collect + WS push entirely (the snapshot wouldn't have a
        # widget reader, so there's no point even sampling). The
        # default `has_any_clients`-only gate from v1.2.8 still
        # polled whenever a wallpaper page was open; v1.2.10's
        # widget-aware gate is the proper "zero cost when nothing
        # consumes the data" behaviour.
        self._should_poll = should_poll
        self._stop = threading.Event()
        self._last_net = None       # (sent, recv) from previous tick
        self._last_net_ts = 0.0
        self._boot_time = time.time()
        if _HAS_PSUTIL:
            try:
                self._boot_time = psutil.boot_time()
            except Exception:
                pass

    def start(self):
        if not _HAS_PSUTIL:
            print("[sysstats] psutil missing — CPU / RAM / Net widgets will show 'n/a'")
            return
        threading.Thread(target=self._run, daemon=True, name="sysstats-poll").start()
        print("[sysstats] poller running (1 Hz)")

    def stop(self):
        self._stop.set()

    def _run(self):
        # Seed the per-CPU sampler so the first reading isn't a misleading 0
        # (psutil.cpu_percent compares against a previous probe).
        try: psutil.cpu_percent(interval=None)
        except Exception: pass
        while not self._stop.is_set():
            # v1.2.10: widget-aware idle-gate. Skip psutil's full
            # collect + push when no widget consuming sysstats data
            # (cpu-meter, ram-meter, hardware-sensor via hwmon merge,
            # now-playing via nowplaying merge) is placed.
            try:
                poll = self._should_poll() if self._should_poll else \
                       bool(self.broadcaster.has_any_clients())
            except Exception:
                poll = True
            if poll:
                try:
                    snap = self._collect()
                    self.broadcaster.push_sysstats_threadsafe(snap)
                except Exception as e:
                    print(f"[sysstats] tick failed: {e}")
            if self._stop.wait(1.0):
                return

    def _collect(self) -> dict:
        cpu = float(psutil.cpu_percent(interval=None))
        mem = psutil.virtual_memory()
        ram = float(mem.percent)
        # net_io_counters is monotonically increasing; derive a rate by
        # diffing against the previous sample. First call yields 0 since
        # we have no baseline yet.
        now = time.monotonic()
        net = psutil.net_io_counters()
        if self._last_net and self._last_net_ts:
            dt = max(1e-3, now - self._last_net_ts)
            net_down = max(0.0, (net.bytes_recv - self._last_net[0]) / dt)
            net_up   = max(0.0, (net.bytes_sent - self._last_net[1]) / dt)
        else:
            net_down = 0.0
            net_up   = 0.0
        self._last_net    = (net.bytes_recv, net.bytes_sent)
        self._last_net_ts = now
        snap = {
            "cpu":     round(cpu, 1),
            "ram":     round(ram, 1),
            "netDown": round(net_down, 0),
            "netUp":   round(net_up, 0),
            "uptime":  int(time.time() - self._boot_time),
            "ts":      int(time.time() * 1000),
        }
        if self.hwmon is not None:
            # Per-sensor sub-dict: { "AMD Ryzen … / Temperatures / Core …":
            # { value, raw, unit }, … }. Empty when LHM isn't running so
            # widgets can show their `--` placeholder instead of stale data.
            snap["hwmon"] = self.hwmon.get_snapshot()
        if self.nowplaying is not None:
            np_snap = self.nowplaying.get_snapshot()
            if np_snap:
                snap["nowPlaying"] = np_snap
        return snap
