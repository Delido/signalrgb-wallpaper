"""WebSocket clients: frames, settings pushes, keepalive, request dispatch."""

from __future__ import annotations

import asyncio
import json

from .http_routes import HttpRoutes
from .i18n import current_lang
from .updater import _parse_version
from .version import MIN_WALLPAPER_VERSION, WALLPAPER_VERSION, WS_PROTOCOL_VERSION
from .wire import (
    PONG_SENTINEL,
    _cors_origin_value,
    _encode_frame,
    encode_binary_frame,
    encode_ping_frame,
    encode_text_frame,
    http_error,
    make_handshake,
    parse_http_headers,
    parse_query_role,
    parse_query_screen,
    read_client_text_frame,
)


# ============================================================================
# Broadcaster — UDP fan-out + settings push
# ============================================================================

def _frame_max_delta(a: bytes, b: bytes, stride: int = 5) -> int:
    """Largest per-byte difference between two equal-length frames,
    sampled every `stride` bytes (5 is coprime with 3, so every colour
    channel is sampled). ~0.15 ms for a 114x64 grid in pure Python; a
    change the sample misses still goes out after FRAME_COALESCE_MAX_S."""
    return max((abs(x - y) for x, y in zip(a[7::stride], b[7::stride])), default=0)


class Broadcaster(HttpRoutes):
    """
    Routes UDP datagrams to WS clients filtered by screen-index, and pushes
    settings updates as JSON text frames. The asyncio loop drives all I/O;
    cross-thread calls (e.g. tray->push_settings) use call_soon_threadsafe.
    """

    def __init__(self, loop: asyncio.AbstractEventLoop, get_settings, get_screen_count, update_background, get_paused, on_widget_command, get_bridge_state=None, get_fullscreen_anywhere=None):
        self.loop = loop
        self.get_settings = get_settings        # callable(screen:int)->dict
        self.get_screen_count = get_screen_count  # callable()->int (1..N_SCREENS)
        self.update_background = update_background  # callable(screen:int, png_bytes:bytes)->bool
        self.get_paused = get_paused            # callable()->bool (fullscreen-induced pause)
        # v2.5.1: callable()->bool — is a fullscreen app on ANY monitor?
        # Optional and None-safe: distinct from get_paused, which only
        # covers the foreground window. Advisory only; never gates frames.
        self.get_fullscreen_anywhere = get_fullscreen_anywhere
        self.on_widget_command = on_widget_command  # callable(screen:int, msg:dict)->None
        # v1.2.1: callable()->dict of bridge-scoped (non-per-screen)
        # booleans the Configurator's System section reads (fullscreenPause,
        # updateCheckEnabled, allowBetas, presetHotkeysEnabled). Optional
        # so older callers don't break; defaults to an empty dict.
        self.get_bridge_state = get_bridge_state or (lambda: {})
        # The hwmon provider is wired in after construction (BridgeRuntime
        # builds the broadcaster before it builds the HwMonPoller). Stays
        # None until then; the /hwmon/sensors endpoint just reports
        # "online: false" if it's missing.
        self.hwmon_provider = None             # set externally; HwMonPoller
        # v1.2.12: similarly set externally by BridgeRuntime once the
        # UdpReceiver exists, so the /config endpoint can surface the
        # per-screen plugin send rate ("Plugin is sending at ~165 fps")
        # for the Configurator's frameRate picker.
        self.udp_provider = None
        self.clients_by_screen: dict[int, set] = {}
        self._lock = asyncio.Lock()
        # v2.2.2: per-client consecutive-skip counter for the slow-
        # client force-close logic. See _client_should_skip().
        self._client_skip_count: dict = {}
        # v2.4.1: per-client last-seen timestamp (loop clock), refreshed
        # on every inbound frame — including pongs to our keepalive ping.
        # _keepalive_loop() reaps anything that hasn't spoken within
        # CLIENT_IDLE_TIMEOUT_S. Fixes the stuck "bridge offline" card
        # after a Windows sleep/resume: the loopback socket comes back
        # half-open, writes still "succeed" into the transport buffer,
        # so without an explicit liveness probe neither side ever
        # notices the peer is gone. See issue #2.
        self._client_last_seen: dict = {}
        # v1.2.12: per-screen last-broadcast timestamp for the
        # outgoing rate cap. The interval per screen comes from the
        # screen's `frameRate` setting (20 / 30 / 60 Hz); the page
        # gates its renderFrame at the same value so the bridge
        # never wastes a WS frame the page would just drop.
        self._last_broadcast_per_screen: dict[int, float] = {}
        # v2.7.0-beta.9: last frame sent per screen and when (see
        # FRAME_KEEPALIVE_S in broadcast_frame).
        self._frame_last: dict[int, tuple] = {}
        # v1.4.0: per-frame tap callbacks. `add_frame_tap(cb)` registers
        # one; `cb(screen, rgb_payload)` is called sync on the loop
        # thread for every frame that passes the rate cap above. Used
        # by the OpenRGB output manager + reserved for sACN/E1.31.
        self._frame_taps: list = []
        # Fallback default if a screen's settings haven't been
        # surfaced yet (race with first frame after startup).
        self._BROADCAST_INTERVAL_S = 1.0 / 30.0

    # ----- v2.4.1: WS keepalive / half-open socket detection -----
    #
    # Interval between server→client pings. Every inbound frame counts
    # as liveness, so on a healthy connection that's chatty in both
    # directions this rarely has to do real work.
    KEEPALIVE_INTERVAL_S = 20.0
    # A client that hasn't sent ANY frame within this window is treated
    # as gone and force-closed. Must be comfortably more than one ping
    # interval so a single dropped pong doesn't reap a live client;
    # 50 s gives us two full ping cycles of slack.
    CLIENT_IDLE_TIMEOUT_S = 50.0

    def note_client_seen(self, writer) -> None:
        """Refresh a client's last-seen stamp. Called from the WS read
        loop for every inbound frame (text, pong, or ignored binary) —
        anything arriving at all proves the socket is still live."""
        try:
            self._client_last_seen[writer] = self.loop.time()
        except Exception:
            pass

    async def _keepalive_loop(self):
        """Ping every client on an interval and reap the ones that have
        gone quiet.

        This is the server half of the sleep/resume fix (issue #2). The
        important part isn't the ping itself but the `await drain()`
        below: broadcast_frame() writes without draining, so on a
        half-open socket the bytes just pile into the transport buffer
        and no exception is ever raised. Draining forces the write
        through the kernel, which surfaces the dead peer as an
        OSError — at which point we can close the socket properly and
        let the page's existing onclose → reconnect path take over."""
        while True:
            try:
                await asyncio.sleep(self.KEEPALIVE_INTERVAL_S)
                now = self.loop.time()
                async with self._lock:
                    clients = [w for s in self.clients_by_screen.values()
                               for w in s]
                if not clients:
                    continue
                ping = encode_ping_frame()
                for w in clients:
                    # Never seen a frame from this client yet (just
                    # connected)? Seed the stamp so the first pass
                    # doesn't reap it before it has had a chance.
                    seen = self._client_last_seen.get(w)
                    if seen is None:
                        self._client_last_seen[w] = now
                        seen = now
                    if now - seen > self.CLIENT_IDLE_TIMEOUT_S:
                        print(f"[ws] client idle for "
                              f"{now - seen:.0f}s — closing (stale socket)")
                        await self.remove(w)
                        continue
                    try:
                        w.write(ping)
                        # The drain is the actual probe — see docstring.
                        await w.drain()
                    except Exception:
                        print("[ws] keepalive ping failed — closing client")
                        await self.remove(w)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"[ws] keepalive loop error: {e}")

    def add_frame_tap(self, callback) -> None:
        """v1.4.0: register a `callback(screen: int, rgb_payload: bytes)`
        that fires for every UDP frame after the rate cap. Used by the
        OpenRGB output manager (and reserved for the sACN/E1.31 emitter
        on the roadmap) to mirror the wallpaper's live colour stream
        out to external consumers without coupling them to the WS
        broadcast path. Listeners must be cheap — they run sync on the
        asyncio loop thread."""
        if callable(callback) and callback not in self._frame_taps:
            self._frame_taps.append(callback)

    def remove_frame_tap(self, callback) -> None:
        try:
            self._frame_taps.remove(callback)
        except ValueError:
            pass

    def _broadcast_interval_for(self, screen: int) -> float:
        """Look up the broadcast interval (seconds) for a given
        screen. Reads the `frameRate` setting via the get_settings
        callback wired at construction time; gracefully falls back
        to the 30 Hz default when the setting is missing or invalid."""
        try:
            rate = int(self.get_settings(screen).get("frameRate", 30))
        except Exception:
            return self._BROADCAST_INTERVAL_S
        if rate <= 0 or rate > 240:
            return self._BROADCAST_INTERVAL_S
        return 1.0 / float(rate)

    def handle_client_message(self, screen: int, msg: dict):
        """Route a decoded JSON message from a wallpaper page. All widget
        mutations live here; future client→server messages slot in next to
        them. Runs on the asyncio loop thread."""
        t = msg.get("type")
        if t in ("widget-update", "widget-add", "widget-remove",
                 "widgets-set", "widgets-lock",
                 "quick-look-apply", "quick-look-undo",
                 "setting-update", "viewport", "bridge-setting-update",
                 "system-action",
                 "preset-save", "preset-apply", "preset-clear",
                 "screen-reset",
                 "profile-add", "profile-update", "profile-remove"):
            try:
                self.on_widget_command(screen, msg)
            except Exception as e:
                print(f"[ws] command failed: {e}")
        # Unknown types are silently dropped — clients on a newer protocol
        # version shouldn't crash an older bridge.

    # ----- client lifecycle -----

    # v2.7.0-beta.9: resend interval for an unchanged frame.
    FRAME_KEEPALIVE_S = 1.0
    # v2.7.0-beta.10: changes below FRAME_COALESCE_DELTA (of 255, any
    # channel, against the last frame SENT) are held back for at most
    # FRAME_COALESCE_MAX_S. Larger changes go out at once, so fast effects
    # are untouched. Switchable: System -> More settings.
    FRAME_COALESCE_DELTA = 6
    FRAME_COALESCE_MAX_S = 0.25
    coalesce_small_changes = True

    async def add(self, writer, screen: int, role: str = "wallpaper"):
        # A page that just connected must not wait for the keepalive to
        # see the current colours: forget what this screen last sent.
        self._frame_last.pop(screen, None)
        async with self._lock:
            self.clients_by_screen.setdefault(screen, set()).add(writer)
            # Side-table for client roles so the Status dialog can
            # count only the actual wallpaper pages and not e.g. the
            # user's own open Configurator tab.
            if not hasattr(self, "client_roles"):
                self.client_roles = {}
            self.client_roles[writer] = role
            # v2.4.1: seed the liveness stamp so _keepalive_loop() gives
            # this client a full idle window before considering it stale.
            self._client_last_seen[writer] = self.loop.time()
            total = sum(len(s) for s in self.clients_by_screen.values())
        print(f"[+] ws screen={screen} role={role} (total: {total})")
        # Push current settings immediately so the page can paint with the
        # right background / layout before the first frame arrives.
        try:
            settings = self.get_settings(screen)
            writer.write(encode_text_frame(json.dumps({
                "type": "settings", "screen": screen,
                "data": settings, "language": current_lang(),
                "screenCount": int(self.get_screen_count()),
                "profiles": self._get_profiles_for_push(),
                "bridge": self.get_bridge_state(),
                # v1.5.0-beta plugin API: catalogue of discovered
                # 3rd-party widget plugins. The Configurator surfaces
                # them in the picker as `plugin/<name>` entries, and
                # the wallpaper page renders each instance into a
                # sandboxed iframe.
                "plugins": self._get_plugin_catalogue(),
                "wsProtocolVersion": WS_PROTOCOL_VERSION,
            })))
        except Exception as e:
            print(f"[ws] initial settings push failed: {e}")
        # Also push the current paused state so a page that connects mid-
        # game starts paused (rather than rendering a brief flash of glow
        # before the next state change fires).
        try:
            writer.write(encode_text_frame(json.dumps({"type": "paused", "paused": bool(self.get_paused())})))
        except Exception as e:
            print(f"[ws] initial paused push failed: {e}")
        # v2.5.1: and the fullscreen-anywhere state, for the same
        # reason — a page that connects while a game is already running
        # would otherwise wait for the next flip before it learns why
        # no frames are arriving, and show the wrong card until then.
        try:
            fs = False
            if self.get_fullscreen_anywhere:
                fs = bool(self.get_fullscreen_anywhere())
            writer.write(encode_text_frame(json.dumps(
                {"type": "fullscreen", "active": fs})))
        except Exception as e:
            print(f"[ws] initial fullscreen push failed: {e}")

    async def remove(self, writer):
        async with self._lock:
            if hasattr(self, "client_roles"):
                self.client_roles.pop(writer, None)
            # v2.5.0: same lifetime as client_roles. Without this the
            # table keeps every writer that ever connected, and a
            # long-running bridge reports versions of pages that closed
            # hours ago.
            if hasattr(self, "client_wallpaper_versions"):
                self.client_wallpaper_versions.pop(writer, None)
            # v2.2.2: drop any pending slow-client skip counter so the
            # dict doesn't grow over a long uptime as clients churn.
            self._client_skip_count.pop(writer, None)
            # v2.4.1: same for the keepalive liveness stamp.
            self._client_last_seen.pop(writer, None)
            removed_from = None
            for screen, clients in list(self.clients_by_screen.items()):
                if writer in clients:
                    clients.discard(writer)
                    if removed_from is None:
                        removed_from = screen
            # v2.4.1: always close the transport, even when the writer
            # wasn't in any screen set. remove() is now called from the
            # keepalive reaper as well as the read loop, so it can race
            # with itself; a second call must still be a safe no-op but
            # must never leave a stale socket open.
            try: writer.close()
            except Exception: pass
            if removed_from is not None:
                total = sum(len(s) for s in self.clients_by_screen.values())
                print(f"[-] ws screen={removed_from} (total: {total})")

    def has_any_clients(self) -> bool:
        """Lock-free snapshot of whether ANY wallpaper page is currently
        connected (any screen, any role). Pollers use this as an idle
        gate so they don't drive their respective IPC pipelines (SMTC,
        LHM HTTP, psutil collect + JSON broadcast) when no widget on a
        live page can render the result. CPython dict-values iteration
        is atomic; race with an in-flight add() at worst drops one
        tick, recovered next second."""
        try:
            for s in self.clients_by_screen.values():
                if s:
                    return True
            return False
        except Exception:
            return True   # fail open — prefer wasted poll over silent break

    def has_clients_for(self, screen: int) -> bool:
        """Lock-free snapshot of whether any wallpaper page is currently
        listening on a given screen. Used by UdpReceiver.datagram_received
        as a sync short-circuit: if nobody's listening, skip the whole
        broadcast pipeline (no asyncio.Task, no frame encode). CPython
        dict reads are atomic so we don't need to await self._lock here
        — a false negative just drops one frame, which the next datagram
        recovers from instantly."""
        try:
            s = self.clients_by_screen.get(int(screen))
            return bool(s)
        except Exception:
            return False

    # ----- broadcasting (called from asyncio loop) -----

    # v1.2.18: backpressure threshold for the per-client TCP send
    # buffer. Above this we drop frames for that client instead of
    # adding to its pending writes. The wallpaper page reads WS
    # binary frames at variable speed (heavy widget tick + paint can
    # block the main thread); without backpressure the asyncio
    # StreamWriter's buffer grew indefinitely → 590 MB resident
    # observed in v1.1 / early v1.2 testing. 256 KiB ≈ 80 frames at
    # the typical 16×9×3 = 432-byte single-packet payload, or ~5
    # full-grid 32×32 frames; plenty of headroom for a brief
    # client-side hitch without dropping anything visible, but caps
    # the leak.
    _CLIENT_WRITE_BUFFER_LIMIT = 256 * 1024
    # v2.2.2: backpressure-skip cap. Pre-2.2.2 a client whose
    # transport buffer stayed permanently over the limit was skipped
    # forever — never closed, never removed. A backgrounded browser
    # tab that throttled its event loop could leak ~256 KiB indefinitely
    # while we kept it in clients_by_screen. After this many consecutive
    # skips across all push paths we treat the client as dead and
    # close it. 200 skips ≈ 6 s at 30 Hz broadcast, ≈ 20 s at the
    # settings-push rate — a real user momentary stall stays well under
    # this; a truly stuck client gets reaped.
    _SLOW_SKIP_FORCE_CLOSE_THRESHOLD = 200

    def _client_should_skip(self, w) -> bool:
        """Per-client backpressure decision: returns True when the
        transport buffer is over the limit AND the consecutive skip
        counter hasn't tripped the force-close threshold. Tracks the
        counter as a side effect so a series of skips eventually reaps
        the client instead of leaking the buffer forever. Returns False
        (= 'write the frame') in the normal happy path, which also
        resets the counter."""
        tr = w.transport
        if tr is None:
            return False
        # v2.4.1: a transport that's already closing must not be written
        # to. Pre-2.4.1 this only surfaced as an exception on write();
        # after a sleep/resume the socket can sit closing for a while,
        # so check explicitly and let the caller reap it.
        if tr.is_closing():
            return False
        if tr.get_write_buffer_size() <= self._CLIENT_WRITE_BUFFER_LIMIT:
            # Healthy — reset the consecutive-skip count.
            self._client_skip_count.pop(w, None)
            return False
        # Over the limit: count this skip, force-close if we've
        # crossed the threshold (caller treats us as dead).
        n = self._client_skip_count.get(w, 0) + 1
        self._client_skip_count[w] = n
        if n >= self._SLOW_SKIP_FORCE_CLOSE_THRESHOLD:
            try:
                tr.close()
            except Exception:
                pass
            self._client_skip_count.pop(w, None)
            return False  # caller will catch the closed transport via .write()
        return True

    async def broadcast_frame(self, screen: int, payload: bytes):
        # Skip while paused — no point shipping per-frame UDP-derived
        # bytes when the wallpaper page is going to drop them anyway. The
        # plugin keeps sending, the bridge just absorbs.
        try:
            if self.get_paused():
                return
        except Exception:
            pass
        # v1.2.12: per-screen outgoing rate cap, driven by the
        # screen's `frameRate` setting (20 / 30 / 60 Hz). Closes the
        # pipeline at the source so a chatty plugin (Solid Color at
        # ~200 fps) doesn't make WebView2 decode 5×-6× more WS
        # frames than the page will ever render.
        now = self.loop.time()
        last = self._last_broadcast_per_screen.get(screen, 0.0)
        if now - last < self._broadcast_interval_for(screen):
            return
        self._last_broadcast_per_screen[screen] = now
        # v1.4.0: frame taps. Any registered listener (currently the
        # OpenRGB output manager, future sACN/E1.31 emitter etc.) sees
        # the raw RGB payload before we wrap it for WS. Tap runs sync
        # on the loop thread — listeners must be cheap; anything that
        # does I/O should hand off to a worker.
        for tap in self._frame_taps:
            try:
                tap(screen, payload)
            except Exception as e:
                print(f"[broadcast] frame tap failed: {e}")
        # v2.7.0-beta.9: do not resend an unchanged frame. SignalRGB keeps
        # sending 25-30 frames/s even for a static colour, and every one
        # made the page putImageData() the grid canvas, which re-runs the
        # full-viewport blur and has DWM recompose the desktop: ~4 % GPU in
        # the two Lively WebViews plus DWM, with 0 of 250 frames differing
        # in 10 s (measured). One copy per FRAME_KEEPALIVE_S keeps the
        # page's "nothing arriving" check (15 s) satisfied. The taps above
        # still see every frame: DMX receivers need a continuous stream.
        last = self._frame_last.get(screen)
        if last is not None:
            age = now - last[1]
            if last[0] == payload:
                if age < self.FRAME_KEEPALIVE_S:
                    return
            elif (self.coalesce_small_changes and age < self.FRAME_COALESCE_MAX_S
                    and len(last[0]) == len(payload)
                    and _frame_max_delta(last[0], payload) < self.FRAME_COALESCE_DELTA):
                # v2.7.0-beta.10: a change too small to see under the blur
                # (Neon Shift: 1-2 of 255 per frame, 8-10 changed frames/s)
                # waits until it adds up or FRAME_COALESCE_MAX_S passes.
                # Each forwarded frame costs a DWM recomposition of the
                # desktop (~0.3 % GPU per update/s, measured).
                return
        self._frame_last[screen] = (bytes(payload), now)
        async with self._lock:
            clients = list(self.clients_by_screen.get(screen, ()))
            # v1.5.0-beta hotfix: exclude `role=configurator` clients
            # from per-frame glow broadcasts. The Configurator's main
            # WS drops binary frames in its onmessage handler anyway,
            # but the browser still allocates an ArrayBuffer per
            # arrival. At 60-200 Hz × 4 screens that's 6 MB/s heap
            # churn on the user's tab (visible in DevTools as the
            # sawtooth heap growth that pegs Animation work to
            # ~100 %). Skipping them server-side cuts the wallpaper-
            # page render pipeline's overhead too: encode_binary_frame
            # runs once but isn't fanned to no-op receivers.
            roles = getattr(self, "client_roles", {}) or {}
            clients = [w for w in clients
                       if roles.get(w, "wallpaper") != "configurator"]
        if not clients:
            return
        frame = encode_binary_frame(payload)
        dead = []
        for w in clients:
            try:
                # v1.2.18: per-client backpressure. transport.get_write_buffer_size()
                # is the StreamWriter's pending-bytes counter; if it's
                # above our cap the client is reading slower than we're
                # writing and adding more frames just leaks memory. The
                # plugin sends a fresh frame every ~16 ms anyway, so a
                # dropped frame here costs the user at most one render.
                if self._client_should_skip(w):
                    continue
                w.write(frame)
            except Exception:
                dead.append(w)
        for w in dead:
            await self.remove(w)

    async def push_pause(self, paused: bool):
        async with self._lock:
            all_clients = [w for clients in self.clients_by_screen.values() for w in clients]
        if not all_clients:
            return
        msg = json.dumps({"type": "paused", "paused": bool(paused)})
        frame = encode_text_frame(msg)
        dead = []
        for w in all_clients:
            try:
                if self._client_should_skip(w):
                    continue
                w.write(frame)
            except Exception:
                dead.append(w)
        for w in dead:
            await self.remove(w)
        print(f"[push] paused={paused} -> {len(all_clients)} client(s)")

    def push_pause_threadsafe(self, paused: bool):
        asyncio.run_coroutine_threadsafe(self.push_pause(paused), self.loop)

    async def push_fullscreen(self, active: bool):
        """v2.5.1: tell every page whether a fullscreen app is running
        on some monitor. Purely advisory — the page uses it to decide
        whether a frame drought is worth reporting, never to stop
        rendering. An older bundle ignores the unknown message type."""
        async with self._lock:
            all_clients = [w for clients in self.clients_by_screen.values() for w in clients]
        if not all_clients:
            return
        frame = encode_text_frame(json.dumps(
            {"type": "fullscreen", "active": bool(active)}))
        dead = []
        for w in all_clients:
            try:
                if self._client_should_skip(w):
                    continue
                w.write(frame)
            except Exception:
                dead.append(w)
        for w in dead:
            await self.remove(w)
        print(f"[push] fullscreen={active} -> {len(all_clients)} client(s)")

    def push_fullscreen_threadsafe(self, active: bool):
        asyncio.run_coroutine_threadsafe(self.push_fullscreen(active), self.loop)

    async def push_reload_all(self):
        """Tell every connected wallpaper page to `location.reload()`.
        Skips the Configurator (role=configurator) so we don't yank
        the user's open settings tab from under them. Used by the
        tray's *Reload wallpaper pages* entry to force a refresh
        after a v0.X.Y upgrade so users don't have to manually re-
        import the Lively/WE bundle for every JS update."""
        async with self._lock:
            roles = getattr(self, "client_roles", {}) or {}
            all_clients = [w for clients in self.clients_by_screen.values() for w in clients]
            # Filter to wallpaper-role clients only.
            targets = [w for w in all_clients
                       if roles.get(w, "wallpaper") in ("wallpaper", "preview")]
        if not targets:
            return
        msg = json.dumps({"type": "reload"})
        frame = encode_text_frame(msg)
        dead = []
        for w in targets:
            try:
                if self._client_should_skip(w):
                    continue
                w.write(frame)
            except Exception:
                dead.append(w)
        for w in dead:
            await self.remove(w)
        print(f"[push] reload -> {len(targets)} wallpaper page(s)")

    def push_reload_all_threadsafe(self):
        asyncio.run_coroutine_threadsafe(self.push_reload_all(), self.loop)

    async def push_settings(self, screen: int, settings: dict):
        async with self._lock:
            clients = list(self.clients_by_screen.get(screen, ()))
        if not clients:
            return
        # Surface the active UI language alongside the per-screen data so
        # the Configurator can localise itself off a single push.
        msg = json.dumps({"type": "settings", "screen": screen,
                          "data": settings, "language": current_lang(),
                          "screenCount": int(self.get_screen_count()),
                          "profiles": self._get_profiles_for_push(),
                          "bridge": self.get_bridge_state(),
                          "wsProtocolVersion": WS_PROTOCOL_VERSION})
        frame = encode_text_frame(msg)
        dead = []
        for w in clients:
            try:
                if self._client_should_skip(w):
                    continue
                w.write(frame)
            except Exception:
                dead.append(w)
        for w in dead:
            await self.remove(w)
        print(f"[push] settings -> screen={screen} ({len(clients)} clients)")

    # ----- thread-safe entry from non-asyncio threads (tray callback) -----

    def push_settings_threadsafe(self, screen: int, settings: dict):
        asyncio.run_coroutine_threadsafe(self.push_settings(screen, settings), self.loop)

    def _get_profiles_for_push(self) -> list:
        """Pull the latest profiles list from the runtime config. Returns
        an empty list when the runtime hasn't been wired in yet (defensive
        — the Broadcaster's request handlers and the WS-open path can fire
        before bridge_runtime is set in start())."""
        rt = getattr(self, "bridge_runtime", None)
        if rt is None:
            return []
        try:
            with rt.config_lock:
                return list(rt.config.get("profiles", []) or [])
        except Exception:
            return []

    def _get_plugin_catalogue(self) -> list:
        """v1.5.0-beta plugin API: list of {name, label, iconSvg,
        defaultSize, defaultOptions, version, author, description}
        the wallpaper page + Configurator use to render plugin
        widgets. Empty list when no plugins are installed or the
        registry isn't wired yet."""
        reg = getattr(self, "plugin_registry", None)
        if reg is None:
            return []
        try:
            # Strip the absolute `folder` path before pushing — the
            # wallpaper page + Configurator address plugins via the
            # `/plugins/<name>/…` URL, never via the on-disk path.
            return [{k: v for k, v in p.items() if k != "folder"}
                    for p in reg.list_plugins()]
        except Exception:
            return []

    async def push_sysstats(self, snapshot: dict):
        """Broadcast a single sysstats payload to every connected client.
        snapshot keys: cpu (0..100), ram (0..100), netDown / netUp (bytes/s),
        uptime (seconds), and 'ts' (epoch ms).
        v1.2.7: snapshot client list FIRST and skip the JSON encode +
        text-frame wrap if nobody's listening. Previously the bridge
        json.dumps()'d a fresh sysstats payload every second forever
        even when no wallpaper page was connected — small per-call,
        but adds heap pressure across a 12 h session. Also applies
        the per-client 256 KiB backpressure cap broadcast_frame uses.
        """
        async with self._lock:
            all_clients = [w for clients in self.clients_by_screen.values() for w in clients]
        if not all_clients:
            return
        msg = json.dumps({"type": "sysstats", "data": snapshot})
        frame = encode_text_frame(msg)
        dead = []
        for w in all_clients:
            try:
                if self._client_should_skip(w):
                    continue
                w.write(frame)
            except Exception: dead.append(w)
        for w in dead:
            await self.remove(w)

    def push_sysstats_threadsafe(self, snapshot: dict):
        asyncio.run_coroutine_threadsafe(self.push_sysstats(snapshot), self.loop)

    # ----- TCP accept handler (HTTP or WS upgrade) -----

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Accept one HTTP request (or a WS upgrade) and dispatch it.

        Every route below used to be an inline `if` in this function,
        which had grown to 1611 lines — 13 % of this file in a single
        body, and the path every request the bridge serves goes through.
        The bodies moved into `_route_*` methods verbatim; only the
        dispatch moved.

        HOW A ROUTE SIGNALS THAT IT HANDLED THE REQUEST

        By closing the writer, not by returning a value. Every handler
        already ends its successful path with `writer.close()` — all 32
        of them, including the two /api ones that delegate to
        `_handle_api_request` — so the existing code already carries the
        signal. The alternative (return a sentinel) would have meant
        rewriting 55 bare `return` statements inside the handler bodies,
        several of which sit in nested helper functions where `return`
        means something entirely different. That edit is the kind whose
        mistakes are silent, and there was no reason to make it.

        FALL-THROUGH IS LOAD-BEARING

        Four routes match on a path prefix but decline once they inspect
        it further — POST /screen/<N>/… when the third segment is
        neither "background" nor "settings", and GET /wallpaper/… and
        /plugins/… when the file does not resolve. They leave the writer
        open and the chain continues, which is how /api/v1/… still gets
        reached after the broad `if method == "GET"` block above it.
        tests/test_http_routing.py pins that behaviour.

        ORDER MATTERS. `/config` is matched exactly rather than by
        prefix so it cannot swallow `/configurator`; several routes
        overlap similarly. Reordering these calls changes which handler
        answers what.
        """
        try:
            request = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=5)
        except (asyncio.IncompleteReadError, asyncio.TimeoutError):
            writer.close()
            return

        headers = parse_http_headers(request)
        first_line = request.split(b"\r\n", 1)[0].decode("latin1", "replace")
        parts = first_line.split(" ", 2)
        method = parts[0] if len(parts) >= 1 else ""
        target = parts[1] if len(parts) >= 2 else ""

        if headers.get(b"upgrade", b"").lower() == b"websocket":
            return await self._serve_websocket(reader, writer, request, target)

        await self._route_image(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_feed(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_config(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_screen_background(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_screen_settings(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_builder(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_widgets_skins(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_hwmon_sensors(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_health(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_openrgb_status(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_channel_status(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_list(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_file(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_thumb(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_upload(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_delete(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_pin(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_category(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_transform(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_openfolder(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_packs_list(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_packs_install(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_packs_uninstall(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_tags(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_library_reorder(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_backup(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_restore(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_help(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_help_images(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_configurator(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_wallpaper_assets(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_plugins(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_api_openapi_json(method, target, headers, reader, writer)
        if writer.is_closing():
            return
        await self._route_api_v1(method, target, headers, reader, writer)
        if writer.is_closing():
            return

        http_error(writer, 404, "not found")
        try: await writer.drain()
        except Exception: pass
        try: writer.close()
        except Exception: pass

    async def _on_hello(self, writer, screen: int, msg: dict):
        """v1.2.12: respond to the wallpaper page's hello handshake.
        The page reports the version baked into its bundle (the
        installer stamps `__WALLPAPER_VERSION__` into the index.html
        meta tag at build time).

        v1.5.0-beta: compare against WALLPAPER_VERSION (the wallpaper-
        bundle code's version), NOT APP_VERSION (the bridge's version).
        A bridge-only release like v1.4 / v1.5 doesn't change wallpaper
        code, so a Lively / WE bundle still stamped with the last
        wallpaper-touching release (1.3.0 today) is correct and must
        not raise the "out of date" banner. Only when WALLPAPER_VERSION
        actually bumps — which implies a Workshop re-upload + Lively
        re-import — should older bundles light up the banner.

        The "dev" sentinel from an un-stamped page short-circuits the
        check entirely — local dev trees are allowed to drift."""
        try:
            wv = str(msg.get("wallpaperVersion") or "").strip()
        except Exception:
            wv = ""
        if not wv or wv == "dev":
            return

        # v2.5.0: remember what each page reports, keyed by its writer
        # so it disappears with the connection. get_health_status()
        # surfaces this, which is how the Configurator can mention an
        # out-of-date bundle now that the wallpaper itself stays quiet
        # for anything above MIN_WALLPAPER_VERSION.
        try:
            if not hasattr(self, "client_wallpaper_versions"):
                self.client_wallpaper_versions = {}
            self.client_wallpaper_versions[writer] = wv
        except Exception:
            pass

        try:
            target_t = _parse_version(WALLPAPER_VERSION)
            wp_t = _parse_version(wv)
        except Exception:
            return
        if wp_t >= target_t:
            return

        # v2.5.0: older than current, but is it too old to work?
        #
        # Anything at or above MIN_WALLPAPER_VERSION keeps running as it
        # always did — it simply does not know about whatever was added
        # since. Putting a banner on the desktop for that is noise, and
        # it is the desktop, not an app window: the user cannot dismiss
        # it. Record it where someone looking for it will find it, and
        # leave the wallpaper alone.
        try:
            min_t = _parse_version(MIN_WALLPAPER_VERSION)
        except Exception:
            min_t = None
        if min_t is not None and wp_t >= min_t:
            print(f"[ws] wallpaper bundle older than current on screen={screen}: "
                  f"bundle={wv} current={WALLPAPER_VERSION} "
                  f"(min={MIN_WALLPAPER_VERSION}, still supported — no banner)")
            return

        # Too old to work → push the mismatch on the same writer.
        payload = {
            "type":      "version-mismatch",
            # "bridge" key kept for back-compat with v1.2.12+ wallpaper
            # pages that already render this banner; carries the
            # WALLPAPER_VERSION the page should be at, not APP_VERSION.
            "bridge":    WALLPAPER_VERSION,
            "wallpaper": wv,
        }
        try:
            frame = encode_text_frame(json.dumps(payload))
            writer.write(frame)
            print(f"[ws] wallpaper version mismatch on screen={screen}: "
                  f"expected={WALLPAPER_VERSION}  bundle={wv}")
        except Exception as e:
            print(f"[ws] version-mismatch push failed: {e}")

    async def _serve_websocket(self, reader, writer, request, target):
        # v1.2.13: WS Origin check. Browsers send the page's Origin on
        # the WS handshake; we reject anything not in the allowlist.
        # Without this, a malicious local script the user accidentally
        # loaded (browser tab, mail-client preview, etc.) could open
        # ws://127.0.0.1:17320/?screen=0 and start dispatching
        # `setting-update` / `widget-add` / `system-action` messages
        # against the bridge. Lively / WE WebView2 pages send
        # `Origin: null` (file://-style), which is whitelisted.
        # Tools that connect without an Origin at all (curl, custom
        # plugins, the SignalRGB plugin itself if it ever grows a WS
        # client) keep working — the check is opt-in to refusal.
        try:
            req_headers = parse_http_headers(request)
            origin = req_headers.get(b"origin")
            # v1.2.13.X: route through _cors_origin_value so the same
            # pattern fallback (any `*.localhost` host, covers
            # Wallpaper Engine's random-hex WebView2 origin) applies
            # to the WS handshake as well as the HTTP CORS header.
            if origin and not _cors_origin_value(origin):
                try: origin_str = origin.decode("latin-1", "replace").strip()
                except Exception: origin_str = "<binary>"
                print(f"[ws] rejecting WS handshake from disallowed Origin: {origin_str!r}")
                try:
                    writer.write(
                        b"HTTP/1.1 403 Forbidden\r\n"
                        b"Content-Length: 0\r\n"
                        b"Connection: close\r\n\r\n"
                    )
                    await writer.drain()
                except Exception: pass
                writer.close()
                return
        except Exception:
            # If anything fails parsing the Origin we fall through to
            # the existing handshake — better to break gracelessly
            # than to lock out a legit client we didn't anticipate.
            pass
        response = make_handshake(request)
        if not response:
            writer.close()
            return
        writer.write(response)
        await writer.drain()
        screen = parse_query_screen(target)
        role = parse_query_role(target)
        await self.add(writer, screen, role)
        try:
            while not writer.is_closing():
                text = await read_client_text_frame(reader)
                if text is None:    # close / EOF
                    break
                # v2.4.1: ANY inbound frame proves the socket is alive —
                # refresh the keepalive stamp before we decide whether
                # the payload itself is interesting.
                self.note_client_seen(writer)
                if text == PONG_SENTINEL:
                    # Pong to our keepalive ping (or a client ping we
                    # must answer per RFC 6455 — cheap enough to always
                    # reply; browsers ignore an unsolicited pong).
                    try:
                        writer.write(_encode_frame(0xA, b""))
                    except Exception:
                        break
                    continue
                if not text:        # ignored frame type (binary, fragmented)
                    continue
                try:
                    msg = json.loads(text)
                except Exception:
                    continue
                # v1.2.12: hello-handshake. The wallpaper page sends
                # this once on WS connect with its bundle's stamped
                # version. We compare against APP_VERSION and, on
                # mismatch, push a `version-mismatch` JSON straight
                # back on the same writer so the page can light up
                # its "re-import bundle" banner. Handled inline here
                # because handle_client_message doesn't see the
                # writer (and broadcasting back to everyone would
                # be wrong — only the stale page should see it).
                if isinstance(msg, dict) and msg.get("type") == "hello":
                    try:
                        await self._on_hello(writer, screen, msg)
                    except Exception as e:
                        print(f"[ws] hello handler failed: {e}")
                    continue
                # v2.4.11: render-path diagnostics. The page reports
                # once a minute which ripple path it is actually using.
                # Logged rather than answered — this exists so the
                # question "is the leaky SVG fallback running?" can be
                # settled from the user's own log instead of from a
                # devtools console they cannot open on a wallpaper.
                # See the _diag block in wallpaper/index.html for why.
                if isinstance(msg, dict) and msg.get("type") == "diag":
                    try:
                        print(
                            f"[diag] screen={screen} "
                            f"gl={int(msg.get('gl') or 0)} "
                            f"svg={int(msg.get('svg') or 0)} "
                            f"no_gl={int(msg.get('usableFalseNoGl') or 0)} "
                            f"no_img={int(msg.get('usableFalseNoImg') or 0)} "
                            f"ctx_lost={int(msg.get('ctxLost') or 0)} "
                            f"ctx_restored={int(msg.get('ctxRestored') or 0)} "
                            # v2.4.4-beta.29: why a texture upload failed.
                            # no_img alone could not distinguish a CORS
                            # refusal from a not-ready GL context from a
                            # texImage2D throw, and all three look the
                            # same from outside the browser.
                            f"tex_ok={int(msg.get('texOk') or 0)} "
                            f"tex_err={int(msg.get('texErr') or 0)} "
                            f"tex_notready={int(msg.get('texNotReady') or 0)} "
                            f"tex_threw={int(msg.get('texThrew') or 0)} "
                            f"tex_kpx={int(msg.get('texBytes') or 0)} "
                            f"heap={int(msg.get('heapMb') or 0)}MB"
                        )
                    except Exception as e:
                        print(f"[diag] malformed report: {e}")
                    continue
                self.handle_client_message(screen, msg)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError):
            pass
        finally:
            await self.remove(writer)
