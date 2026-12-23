"""OpenRGB: output to devices, SDK server, input."""

from __future__ import annotations

import copy
import math
import threading
import time

from .schema import N_SCREENS
from .sources import flat_color_to_sr_frame
from .version import APP_VERSION


# v1.4.0: OpenRGB output channel — talks to OpenRGB's network SDK
# (default localhost:6742) so the live wallpaper-glow colour stream
# also drives the user's OpenRGB-controlled hardware (RAM, fans,
# keyboard, …). See openrgb_client.py for the wire-protocol details.
try:
    from openrgb_client import OpenRGBClient as _OpenRGBClient
    from openrgb_client import OpenRGBError as _OpenRGBError
except Exception as _e:
    _OpenRGBClient = None
    _OpenRGBError = Exception   # so except clauses don't NameError
    print(f"[openrgb] client module load failed: {_e}")

# v1.6.2-beta: OpenRGB-SDK *server* — the inverse of the client above.
# Lets the bridge expose itself to the OpenRGB GUI as a set of virtual
# matrix devices (one per screen). Users can then apply any built-in
# OpenRGB effect (Rainbow Wave, Audio Visualizer, …) to the wallpaper
# without needing SignalRGB in the loop. Same try/except guard so a
# missing module downgrades the feature gracefully.
try:
    from openrgb_server import (
        OpenRgbSdkServer as _OpenRgbSdkServer,
        VirtualDevice as _OpenRgbVirtualDevice,
    )
except Exception as _e:
    _OpenRgbSdkServer = None
    _OpenRgbVirtualDevice = None
    print(f"[openrgb-sdk] server module load failed: {_e}")


# ============================================================================
# OpenRGB output manager (v1.4.0-beta)
# ============================================================================

class OpenRgbOutputManager:
    """v1.4.0-beta MVP: a daemon thread that owns the OpenRGB SDK
    connection and pushes the wallpaper's live glow colour stream out
    to OpenRGB-controlled hardware.

    Pipeline:
      Broadcaster.broadcast_frame
        → frame_tap(screen, payload) [sync, on loop thread]
          → updates self._latest_color[screen] with that frame's
            averaged RGB
      worker thread (this class)
        → at ~30 Hz, pushes self._latest_color[<source_screen>] to
          every OpenRGB device via OpenRGBClient.push_color

    The on-loop tap is intentionally cheap (just averages the RGB
    bytes) so it doesn't slow the WS broadcast path; the worker
    thread owns the network I/O.

    Per-screen routing (which screen drives which device) + per-device
    mode (average vs strip vs custom) are roadmap items — this MVP
    just averages the source-screen colour into every connected
    OpenRGB device.

    Reconnect strategy: on any push failure or initial connect
    failure, sleep with exponential backoff (capped at 30 s) before
    retrying. Disabled-state config check runs every second so the
    user can toggle the feature off without restarting the bridge."""

    PUSH_INTERVAL_S = 1.0 / 30.0   # 30 Hz max output rate to OpenRGB

    def __init__(self, bridge_runtime):
        self.bridge = bridge_runtime
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._client = None        # OpenRGBClient | None
        # v1.5.0-beta spatial-mapping: store the FULL latest RGB grid
        # per screen (w, h, raw_bytes) instead of just an averaged
        # colour. The worker thread samples per device at its
        # configured (x, y) — see _sample_color. CPython dict
        # assignment is atomic so no lock is needed between the
        # frame-tap (loop thread) and the worker (daemon thread).
        # Total memory bounded by N_SCREENS × max_grid × 3, which
        # for SignalRGB's typical 32×32 grid is ~12 KiB.
        self._latest_grid: dict[int, tuple] = {}
        # Status surfaced to /openrgb/status (configurator polls it).
        self._connected = False
        self._last_error: str = ""
        self._last_connect_ts: float = 0.0
        self._device_summary: list = []

    # ── public API ─────────────────────────────────────────────────────

    def start(self) -> None:
        if _OpenRGBClient is None:
            print("[openrgb] client module unavailable — output disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="openrgb-output")
        self._thread.start()
        print("[openrgb] output manager started (will connect on demand)")

    def stop(self) -> None:
        self._stop.set()

    def on_frame(self, screen: int, payload: bytes) -> None:
        """Frame-tap entry point. Called sync on the asyncio loop
        thread for every UDP frame that passes Broadcaster's rate cap.
        v1.5.0-beta spatial-mapping: stores the FULL grid so the
        worker can sample per device at its configured (x, y). The
        Configurator's preview canvas also reads this via the WS
        broadcast — same source-of-truth, no second tap needed."""
        if not self._is_enabled():
            return
        # SignalRGB wire format: [S][R][screen][wH][wL][hH][hL][rgb…]
        if len(payload) < 7:
            return
        w = (payload[3] << 8) | payload[4]
        h = (payload[5] << 8) | payload[6]
        total = w * h
        if total <= 0:
            return
        data = payload[7:7 + total * 3]
        if len(data) < total * 3:
            return
        # Tuple-assignment is atomic in CPython — worker thread either
        # sees the old (w, h, data) triple or the new one, never a
        # partial mix.
        self._latest_grid[screen] = (w, h, bytes(data))

    def _sample_color(self, screen: int,
                      x_norm: float, y_norm: float) -> tuple:
        """Nearest-neighbour sample at the given normalised position
        on `screen`'s latest grid. Returns black when no frame has
        arrived yet (matches the "page is loading" colour the
        wallpaper itself shows)."""
        grid = self._latest_grid.get(screen)
        if grid is None:
            return (0, 0, 0)
        w, h, data = grid
        sx = max(0, min(w - 1, int(x_norm * w)))
        sy = max(0, min(h - 1, int(y_norm * h)))
        off = (sy * w + sx) * 3
        return (data[off], data[off + 1], data[off + 2])

    def _sample_strip(self, screen: int,
                      x1: float, y1: float,
                      x2: float, y2: float,
                      led_count: int) -> list:
        """v1.5.0-beta strip mode: sample `led_count` evenly spaced
        points along the (x1,y1)→(x2,y2) line on `screen`'s latest
        grid. Returns a list of (r,g,b) triples ready for
        `OpenRGBClient.push_strip`. Lets a multi-LED device (RAM,
        light strip, keyboard row) show a gradient that follows
        the wallpaper underneath instead of one averaged colour.

        Endpoints inclusive: LED 0 sits at (x1,y1), LED N-1 at
        (x2,y2). Single-LED devices collapse to the start point —
        equivalent to point mode anchored at (x1,y1)."""
        grid = self._latest_grid.get(screen)
        if grid is None or led_count <= 0:
            return [(0, 0, 0)] * max(0, led_count)
        w, h, data = grid
        out: list = []
        denom = max(1, led_count - 1)
        for i in range(led_count):
            t = i / denom
            xt = x1 + (x2 - x1) * t
            yt = y1 + (y2 - y1) * t
            sx = max(0, min(w - 1, int(xt * w)))
            sy = max(0, min(h - 1, int(yt * h)))
            off = (sy * w + sx) * 3
            out.append((data[off], data[off + 1], data[off + 2]))
        return out

    def get_status(self) -> dict:
        """Snapshot for the Configurator's status polling. Includes
        the connect state, last error, and enumerated device list.

        v1.5.0-beta-hotfix2: also includes the bridge's APP_VERSION
        so the Configurator can detect a stale installer (an Inno
        run that didn't replace a locked exe leaves the running
        process on the previous build), plus the OpenRGB client's
        per-device parseErrors so a misaligned struct surfaces in
        the UI instead of just an empty `devices` list."""
        client = self._client
        # v1.5.0-beta spatial-mapping: re-merge the live deviceMapping
        # into each device entry so a drag in the Configurator shows
        # up on the next poll without waiting for the next connect.
        live_map = self._cfg().get("deviceMapping") or {}
        devices_out = []
        for d in self._device_summary:
            entry = dict(d)
            m = live_map.get(str(entry.get("id")))
            entry["mapping"] = (
                m if isinstance(m, dict) else entry.get("mapping")
                or {"x": 0.5, "y": 0.5}
            )
            devices_out.append(entry)
        return {
            "available":     _OpenRGBClient is not None,
            "enabled":       self._is_enabled(),
            "connected":     self._connected,
            "lastError":     self._last_error,
            "lastConnectTs": self._last_connect_ts,
            "devices":       devices_out,
            "sourceScreen":  self._source_screen(),
            "bridgeVersion": APP_VERSION,
            "protocolUsed":  getattr(client, "protocol_version", 0)
                              if client else 0,
            "parseErrors":   list(getattr(client, "last_parse_errors", []) or [])
                              if client else [],
        }

    # ── config helpers ─────────────────────────────────────────────────

    def _cfg(self) -> dict:
        try:
            with self.bridge.config_lock:
                return dict(self.bridge.config.get("openrgbOutput") or {})
        except Exception:
            return {}

    def _is_enabled(self) -> bool:
        return bool(self._cfg().get("enabled", False))

    def _source_screen(self) -> int:
        try:
            return max(0, int(self._cfg().get("sourceScreen", 0)))
        except Exception:
            return 0

    # ── worker loop ────────────────────────────────────────────────────

    def _run(self) -> None:
        backoff = 2.0
        while not self._stop.is_set():
            if not self._is_enabled():
                # Disabled — close any open connection, idle-wait.
                if self._client and self._client.connected:
                    try: self._client.disconnect()
                    except Exception: pass
                self._connected = False
                if self._stop.wait(1.0):
                    return
                backoff = 2.0
                continue
            cfg = self._cfg()
            host = str(cfg.get("host") or "127.0.0.1")
            port = int(cfg.get("port") or 6742)
            # (Re)connect if needed.
            if self._client is None or not self._client.connected:
                self._client = _OpenRGBClient(host, port)
                if not self._client.connect():
                    self._connected = False
                    self._last_error = "connect failed"
                    self._device_summary = []
                    if self._stop.wait(backoff):
                        return
                    backoff = min(30.0, backoff * 1.5)
                    continue
                self._connected = True
                self._last_error = ""
                self._last_connect_ts = time.time()
                # v1.5.0-beta spatial-mapping: surface each device's
                # current (x, y) position so the Configurator can
                # render markers at the right spot on first paint
                # without an extra round trip.
                _map_now = self._cfg().get("deviceMapping") or {}
                self._device_summary = [
                    {
                        "id": d["id"],
                        "name": d["name"],
                        "ledCount": d["led_count"],
                        "mapping": (
                            _map_now.get(str(d["id"]))
                            if isinstance(_map_now.get(str(d["id"])), dict)
                            else {"x": 0.5, "y": 0.5}
                        ),
                    }
                    for d in self._client.devices
                ]
                backoff = 2.0
                print(f"[openrgb] connected to {host}:{port}, "
                      f"{len(self._client.devices)} device(s)")
            # Push current state to every device. v1.5.0-beta
            # spatial-mapping: each device samples the source-screen's
            # grid at its configured (x, y); a device without an
            # entry in deviceMapping falls back to (0.5, 0.5) which
            # gives the same one-colour-for-everything behaviour as
            # v1.4. Push order is enumerate order; failures cascade
            # the same way as before.
            src_screen = self._source_screen()
            mapping = self._cfg().get("deviceMapping") or {}
            socket_err: str = ""
            for d in self._client.devices:
                led_count = int(d.get("led_count") or 0)
                if led_count <= 0:
                    continue
                pos = mapping.get(str(d["id"]))
                if not isinstance(pos, dict):
                    pos = {"x": 0.5, "y": 0.5}
                try:
                    x_n = float(pos.get("x", 0.5))
                    y_n = float(pos.get("y", 0.5))
                except (TypeError, ValueError):
                    x_n = y_n = 0.5
                # v1.5.0-beta strip mode: when the mapping declares a
                # line (mode=="line" + x2/y2), sample N=led_count
                # points along (x,y)→(x2,y2) and push as a strip so
                # multi-LED devices show a gradient instead of one
                # averaged colour. Otherwise the v1.4-compatible
                # point path runs.
                try:
                    is_line = (pos.get("mode") == "line"
                               and "x2" in pos and "y2" in pos)
                    if is_line:
                        x2_n = float(pos.get("x2", x_n))
                        y2_n = float(pos.get("y2", y_n))
                        colors = self._sample_strip(
                            src_screen, x_n, y_n, x2_n, y2_n, led_count)
                        self._client.push_strip(d["id"], colors)
                    else:
                        color = self._sample_color(src_screen, x_n, y_n)
                        self._client.push_color(d["id"], color)
                except (OSError, _OpenRGBError) as e:
                    socket_err = f"{d.get('name', d['id'])}: {e}"
                    break
                except Exception as e:
                    # Anything else is a programmer bug — log + tear
                    # down the connection so we re-enumerate from
                    # scratch on the next loop pass.
                    socket_err = f"unexpected: {e}"
                    break
            if socket_err:
                self._last_error = f"push failed ({socket_err})"
                try: self._client.disconnect()
                except Exception: pass
                self._connected = False
                if self._stop.wait(1.0):
                    return
                continue
            if self._stop.wait(self.PUSH_INTERVAL_S):
                return


# ============================================================================
# OpenRGB input manager — drives the wallpaper from an OpenRGB device
# ============================================================================

def _hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    """Cheap HSV→RGB conversion for the OpenRGB-SDK effect engine.
    Output is int 0..255 per channel. Pulled into a module-level
    helper so the per-frame loop doesn't pay a method-lookup cost."""
    if s <= 0:
        c = int(v * 255)
        return (c, c, c)
    h6 = (h - int(h)) * 6.0
    sector = int(h6)
    f = h6 - sector
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    if   sector == 0: r, g, b = v, t, p
    elif sector == 1: r, g, b = q, v, p
    elif sector == 2: r, g, b = p, v, t
    elif sector == 3: r, g, b = p, q, v
    elif sector == 4: r, g, b = t, p, v
    else:             r, g, b = v, p, q
    return (int(r * 255), int(g * 255), int(b * 255))


def _rgb_to_hue(rgb: tuple[int, int, int]) -> float:
    """Tiny RGB→hue used by Color Wave so the wave varies around the
    user's picked colour. Saturation/value ignored — only the hue
    angle matters here. Returns 0..1."""
    r, g, b = rgb
    mx = max(r, g, b)
    mn = min(r, g, b)
    if mx == mn:
        return 0.0
    d = mx - mn
    if mx == r:
        h = ((g - b) / d) % 6.0
    elif mx == g:
        h = ((b - r) / d) + 2.0
    else:
        h = ((r - g) / d) + 4.0
    return (h / 6.0) % 1.0


class OpenRgbSdkServerManager:
    """v1.6.2-beta: expose the bridge to the OpenRGB GUI / SDK clients
    as a set of virtual matrix devices (one per screen). Reverse
    direction of the v1.4 OpenRGB output / v1.5 OpenRGB input —
    instead of pulling colours from real devices, we let real
    OpenRGB clients PUSH effects ONTO our virtual devices, and
    map those LED writes onto the wallpaper grid.

    Per-screen virtual device:
        name        "Wallpaper Screen N"
        led_count   = matrix[0] * matrix[1]  (W × H)
        matrix_map  row-major LED indices in W × H cells

    Receiving an UpdateLEDs from any connected SDK client
    forwards the colour array to `_on_update_leds`, which Phase 2
    of the v1.6.2-beta cycle wires into the broadcaster so the
    wallpaper page renders SDK-driven colours alongside the
    existing SignalRGB / OpenRGB-input / sACN sources.

    The server lives in `openrgb_server.py`; this class owns its
    lifecycle, config plumbing, and status surface."""

    def __init__(self, bridge_runtime):
        self.bridge = bridge_runtime
        self._server = None
        self._last_error: str = ""
        # Stashed by _on_update_leds — Phase 2 reads these to forward
        # into the broadcaster. Keyed by screen index. Each entry:
        # (last_colors, ts).
        self._last_frames: dict[int, tuple[list, float]] = {}
        self._frames_lock = threading.Lock()
        # v1.6.2-beta hotfix4: built-in effect engine. Runs at 30 Hz
        # while the server is up, renders each device's active mode
        # (when not Direct), and pushes the result through the same
        # _on_update_leds callback Direct uses. Engine reads device
        # state (mode_index / speed / brightness / color) live so
        # GUI mode picks take effect on the next tick.
        # v1.6.5-beta: each generation gets its OWN Event so a fast
        # reload() can't reach into the new generation and clear the
        # old thread's stop flag. The old Event stays set forever
        # → the old thread exits on its next tick + can never be
        # re-armed by start().
        self._engine_stop: threading.Event | None = None
        self._engine_thread: threading.Thread | None = None

    # ── config helpers ─────────────────────────────────────────────

    def _cfg(self) -> dict:
        with self.bridge.config_lock:
            cfg = self.bridge.config.get("openrgbSdkServer") or {}
            return copy.deepcopy(cfg) if isinstance(cfg, dict) else {}

    def _build_devices(self) -> list:
        """Construct one VirtualDevice per ACTIVE screen from config.matrix.

        Active screen count comes from `config.screenCount` (the
        Configurator's screen-count picker). We deliberately do NOT
        expose all N_SCREENS slots — that surfaced ghost devices in
        the OpenRGB GUI for screens the user hadn't enabled, and
        cluttered the device list for typical 1-screen setups."""
        if _OpenRgbVirtualDevice is None:
            return []
        cfg = self._cfg()
        matrix_cfg = cfg.get("matrix") or {}
        with self.bridge.config_lock:
            sc = int(self.bridge.config.get("screenCount") or 1)
        sc = max(1, min(N_SCREENS, sc))
        devices = []
        for n in range(sc):
            m = matrix_cfg.get(str(n)) or [32, 16]
            if (not isinstance(m, (list, tuple)) or len(m) != 2
                    or not all(isinstance(v, int) and v > 0 for v in m)):
                m = [32, 16]
            w, h = int(m[0]), int(m[1])
            devices.append(_OpenRgbVirtualDevice(
                screen_idx=n,
                name=f"Wallpaper Screen {n + 1}",
                width=w, height=h,
            ))
        return devices

    # ── lifecycle ──────────────────────────────────────────────────

    def start(self) -> None:
        """Start the SDK server if the module loaded AND config has
        `enabled: true`. Returns silently otherwise so existing
        installs that haven't opted in pay zero."""
        if _OpenRgbSdkServer is None:
            print("[openrgb-sdk] server module unavailable — feature off")
            return
        cfg = self._cfg()
        if not cfg.get("enabled"):
            print("[openrgb-sdk] disabled in config — not starting")
            return
        host = str(cfg.get("host") or "127.0.0.1")
        port = int(cfg.get("port") or 6743)
        devices = self._build_devices()
        self._server = _OpenRgbSdkServer(
            devices=devices,
            on_update_leds=self._on_update_leds,
            host=host, port=port,
        )
        if not self._server.start():
            self._last_error = self._server.last_error
            self._server = None
            return
        # Effect engine — renders non-Direct modes at 30 Hz into the
        # same UpdateLEDs callback path Direct uses. v1.6.5-beta:
        # spawn a NEW Event for this generation. The old generation
        # (if any) holds onto its own Event in its closure via
        # _effect_loop's stop_evt argument — start() never reaches
        # in to clear it, so a join-timeout from stop() can't
        # resurrect the old thread.
        stop_evt = threading.Event()
        self._engine_stop = stop_evt
        self._engine_thread = threading.Thread(
            target=self._effect_loop, args=(stop_evt,),
            daemon=True, name="openrgb-sdk-effects")
        self._engine_thread.start()

    def stop(self) -> None:
        if self._engine_stop is not None:
            self._engine_stop.set()
        # v1.6.4-beta: join the engine thread so a fast reload()
        # can't briefly run the old + new engine in parallel. The
        # loop polls its OWN stop event (passed as argument) so a
        # subsequent start() that allocates a fresh Event leaves
        # the old one signalled forever — the old thread exits
        # cleanly even if join() times out.
        prev = self._engine_thread
        if prev is not None and prev.is_alive():
            try: prev.join(timeout=0.2)
            except Exception: pass
        if self._server is not None:
            try: self._server.stop()
            except Exception as e:
                print(f"[openrgb-sdk] stop failed: {e}")
            self._server = None
        self._engine_thread = None
        with self._frames_lock:
            self._last_frames.clear()

    def reload(self) -> None:
        """Tear down + start anew. Called when config.enabled / port /
        matrix changes via the Configurator's setting-update channel."""
        self.stop()
        self.start()

    # ── effect engine ──────────────────────────────────────────────

    def _effect_loop(self, stop_evt: threading.Event) -> None:
        """30-Hz render loop. For each connected device whose active
        mode is NOT Direct, computes the colour array for the current
        frame from the device's mode + speed + brightness + colour,
        then forwards it through _on_update_leds — same path Direct
        uses, so the wallpaper / SourceManager routing stays uniform.

        Direct is skipped because the GUI will be sending its own
        UpdateLEDs writes; running the engine on top would cause
        last-write-wins flicker.

        `stop_evt` is the per-generation stop signal — passed in by
        start() so a subsequent reload()'s start() that allocates a
        fresh Event can't reach in and clear OUR stop flag."""
        TICK_S = 1.0 / 30.0
        t0 = time.monotonic()
        while not stop_evt.is_set():
            if self._server is None:
                if stop_evt.wait(TICK_S):
                    return
                continue
            devices = list(self._server._devices)
            now = time.monotonic() - t0
            for dev in devices:
                if dev.mode_index <= 0:
                    continue   # Direct — engine no-op
                try:
                    colors = self._render_mode(dev, now)
                except Exception as e:
                    print(f"[openrgb-sdk] render {dev.name} failed: {e}")
                    continue
                if colors:
                    try:
                        self._on_update_leds(dev.screen_idx, colors)
                    except Exception as e:
                        print(f"[openrgb-sdk] engine emit failed: {e}")
            if stop_evt.wait(TICK_S):
                return

    def _render_mode(self, dev, now: float) -> list:
        """Compute one frame's worth of (R, G, B) tuples for `dev`.
        Speed slider 0..100 maps to per-mode cadence; brightness
        0..100 scales output linearly."""
        n = dev.led_count
        if n <= 0:
            return []
        # Brightness as 0..1.
        b = max(0.0, min(1.0, dev.brightness / 100.0))
        # Mode index 1..len(BUILTIN_MODES)-1.
        # See openrgb_server.BUILTIN_MODES for the index → name table.
        idx = dev.mode_index
        # Static: solid colour.
        if idx == 1:
            r, g, gb = (int(c * b) for c in dev.color)
            return [(r, g, gb)] * n
        # Speed scaling — map 0..100 to ~0.05..2 Hz.
        spd = max(0.05, dev.speed / 50.0)
        if idx == 2:
            # Breathing — sin(2πft) over device.color.
            amp = 0.5 + 0.5 * math.sin(2 * math.pi * spd * 0.5 * now)
            scale = amp * b
            r, g, bl = (int(c * scale) for c in dev.color)
            return [(r, g, bl)] * n
        if idx == 3:
            # Rainbow — uniform hue cycle across all LEDs.
            h = (now * spd * 0.2) % 1.0
            r, g, bl = _hsv_to_rgb(h, 1.0, b)
            return [(r, g, bl)] * n
        # v1.6.4-beta: direction-aware wave rendering for Rainbow Wave +
        # Color Wave. OpenRGB direction enum:
        #   0 = LEFT, 1 = RIGHT, 2 = UP, 3 = DOWN,
        #   4 = HORIZONTAL, 5 = VERTICAL
        # Vertical (UP/DOWN) iterates rows; HV-axis enums are aliases
        # to one direction each.
        #
        # v1.6.5-beta: OpenRGB convention has LEFT increment hue_base
        # and RIGHT decrement — visually the pattern moves leftward
        # for LEFT, rightward for RIGHT. Our previous wiring inverted
        # this. Swapped: LEFT (d=0) / UP (d=2) now reverse the time
        # sign (-t), RIGHT (d=1) / DOWN (d=3) keep +t. HORIZONTAL
        # (4) / VERTICAL (5) stay as the forward defaults.
        d = dev.direction
        if idx == 4 or idx == 5:
            w, h = dev.width, dev.height
            vertical = (d == 2 or d == 3 or d == 5)
            reverse  = (d == 0 or d == 2)
            extent = h if vertical else w
            line_colors = []
            if idx == 4:
                for i in range(extent):
                    pos = (i / max(1, extent - 1))
                    t = now * spd * 0.2
                    hue = ((pos + (-t if reverse else t))) % 1.0
                    line_colors.append(_hsv_to_rgb(hue, 1.0, b))
            else:
                # v1.6.5-beta: when the user-picked colour is
                # grayscale (default white before any explicit pick),
                # _rgb_to_hue returns 0 → Color Wave centres on red.
                # That's a surprising default. Fall back to a calm
                # cyan-blue (0.55) so the wave reads as "colour
                # wave" rather than "red wave" until the user picks
                # something deliberate.
                base_h = _rgb_to_hue(dev.color)
                if base_h == 0.0 and dev.color[0] == dev.color[1] == dev.color[2]:
                    base_h = 0.55
                for i in range(extent):
                    pos = (i / max(1, extent - 1))
                    t = now * spd * 0.2
                    offset = math.sin(2 * math.pi
                                       * (pos + (-t if reverse else t)))
                    hue = (base_h + 0.15 * offset) % 1.0
                    line_colors.append(_hsv_to_rgb(hue, 1.0, b))
            # Build the W*H output. Vertical: each row r gets
            # line_colors[r] across all W columns. Horizontal: each row
            # gets the full line_colors array repeated.
            out = []
            if vertical:
                for row in range(h):
                    col = line_colors[row]
                    out.extend([col] * w)
            else:
                for _ in range(h):
                    out.extend(line_colors)
            return out
        return []

    # ── UpdateLEDs callback ────────────────────────────────────────

    def _on_update_leds(self, screen_idx: int,
                        colors: list[tuple[int, int, int]]) -> None:
        """Fired by `openrgb_server.OpenRgbSdkServer` for every
        RGBCONTROLLER_UPDATELEDS / UPDATEZONELEDS it receives. Stashes
        the latest array per screen for the status endpoint, then —
        when the screen's configured source is `openrgb-sdk` — encodes
        the colours into the SignalRGB wire format and pushes through
        SourceManager so the wallpaper page renders them like any
        other source frame.

        SourceManager drops emits when the configured source for that
        screen doesn't match; that's the same per-screen gating the
        OpenRGB-input + sACN-input feeds already rely on. If the user
        flips the source picker away from openrgb-sdk on a given
        screen, the existing SignalRGB / OpenRGB-input / sACN feed
        takes over without any explicit re-routing here."""
        if not (0 <= screen_idx < N_SCREENS):
            return
        with self._frames_lock:
            self._last_frames[screen_idx] = (colors, time.time())
        # Build the SignalRGB-format frame from the virtual device's
        # matrix dimensions (W × H). Wire format:
        #   [S][R][screen u8][wH u8][wL u8][hH u8][hL u8][rgb...]
        # We need the width/height we ADVERTISED to OpenRGB so the
        # wallpaper page's zone layout matches the colour array.
        cfg = self._cfg()
        matrix_cfg = cfg.get("matrix") or {}
        dims = matrix_cfg.get(str(screen_idx)) or [32, 16]
        try:
            w = int(dims[0]); h = int(dims[1])
        except (TypeError, ValueError, IndexError):
            w, h = 32, 16
        expected_len = w * h
        # Pad or truncate the incoming colours to exactly W*H. Effects
        # that target a different LED count would otherwise misalign
        # the row stride and produce a slanted picture.
        if len(colors) < expected_len:
            colors = list(colors) + [(0, 0, 0)] * (expected_len - len(colors))
        elif len(colors) > expected_len:
            colors = list(colors)[:expected_len]
        header = bytes((0x53, 0x52, screen_idx & 0xff,
                        (w >> 8) & 0xff, w & 0xff,
                        (h >> 8) & 0xff, h & 0xff))
        body = bytearray(3 * expected_len)
        di = 0
        for r, g, b in colors:
            body[di]     = r & 0xff
            body[di + 1] = g & 0xff
            body[di + 2] = b & 0xff
            di += 3
        payload = header + bytes(body)
        # Route via SourceManager — its `configured_source` check drops
        # the emit silently when the user has the screen pointed at a
        # different source type. No extra plumbing needed for that.
        try:
            self.bridge.source_mgr.emit_threadsafe(
                screen_idx, payload, "openrgb-sdk")
        except Exception as e:
            print(f"[openrgb-sdk] emit failed for screen {screen_idx}: {e}")

    # ── status (Configurator polls every ~2s) ──────────────────────

    def get_status(self) -> dict:
        if self._server is None:
            return {
                "available": _OpenRgbSdkServer is not None,
                "running":   False,
                "lastError": self._last_error,
                "devices":   [],
            }
        s = self._server.status()
        # Decorate with per-screen update timestamps + colour-sample
        # so the UI can show "last frame received 0.2s ago" per device.
        with self._frames_lock:
            samples = {}
            for n, (cols, ts) in self._last_frames.items():
                # First colour as RGB triple, plus ts (epoch s).
                first = list(cols[0]) if cols else None
                samples[str(n)] = {"firstColor": first,
                                    "lastUpdateMs": int(ts * 1000)}
        s["perScreen"] = samples
        s["available"] = True
        return s


class OpenRgbInputManager:
    """v1.5.0-beta: poll OpenRGB devices and feed their current LED
    colours into the wallpaper as a colour source. Mirror image of
    `OpenRgbOutputManager` — same client class, but `get_colors()`
    instead of `push_color()`.

    Per-screen device selection lives in `config.sources[screen]`:
        {type: "openrgb", host, port, deviceIndex}

    Multiple screens can target the same (host, port) — we de-dup
    the connection. Connection failures fall back to the standard
    exponential-backoff retry; the worker idles whenever no screens
    are using the OpenRGB source type."""

    POLL_INTERVAL_S = 1.0 / 30.0

    def __init__(self, bridge_runtime, source_mgr):
        self.bridge = bridge_runtime
        self.source_mgr = source_mgr
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # (host, port) -> OpenRGBClient. One TCP connection per
        # unique endpoint, regardless of how many screens point at it.
        self._clients: dict[tuple[str, int], object] = {}
        self._last_error: str = ""

    def start(self) -> None:
        if _OpenRGBClient is None:
            print("[openrgb-in] client module unavailable — input disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="openrgb-input")
        self._thread.start()
        print("[openrgb-in] input manager started")

    def stop(self) -> None:
        self._stop.set()

    def get_status(self) -> dict:
        return {
            "available":  _OpenRGBClient is not None,
            "endpoints":  [
                {"host": h, "port": p,
                 "connected": bool(getattr(c, "connected", False))}
                for (h, p), c in self._clients.items()
            ],
            "lastError":  self._last_error,
        }

    # ── worker loop ────────────────────────────────────────────────────

    def _openrgb_screens(self) -> list[tuple[int, dict]]:
        """Returns [(screen_idx, src_cfg), …] for screens that the
        user has switched onto the OpenRGB source. Snapshot read; the
        SourceManager handles the actual per-frame gate."""
        out: list[tuple[int, dict]] = []
        try:
            sources = self.bridge.config.get("sources") or {}
            sc = max(1, int(self.bridge.config.get("screenCount") or 1))
            for n in range(sc):
                src = sources.get(str(n)) or {}
                if isinstance(src, dict) and src.get("type") == "openrgb":
                    out.append((n, dict(src)))
        except Exception:
            pass
        return out

    def _client_for(self, host: str, port: int):
        """Get-or-create a connected client for the given endpoint.
        Returns None on connect failure (worker keeps idling)."""
        key = (host, port)
        client = self._clients.get(key)
        if client is not None and client.connected:
            return client
        client = _OpenRGBClient(host, port)
        if not client.connect():
            self._last_error = f"connect failed: {host}:{port}"
            return None
        self._clients[key] = client
        self._last_error = ""
        print(f"[openrgb-in] connected to {host}:{port}, "
              f"{len(client.devices)} device(s)")
        return client

    def _run(self) -> None:
        backoff = 2.0
        while not self._stop.is_set():
            screens = self._openrgb_screens()
            if not screens:
                # No OpenRGB-sourced screens — drop any open connections
                # so the user doesn't see lingering sockets to OpenRGB
                # after switching the screens back to SignalRGB.
                if self._clients:
                    for c in self._clients.values():
                        try: c.disconnect()
                        except Exception: pass
                    self._clients.clear()
                if self._stop.wait(1.0):
                    return
                backoff = 2.0
                continue
            any_failure = False
            for screen, cfg in screens:
                host = str(cfg.get("host") or "127.0.0.1")
                port = int(cfg.get("port") or 6742)
                device_index = max(0, int(cfg.get("deviceIndex") or 0))
                client = self._client_for(host, port)
                if client is None:
                    any_failure = True
                    continue
                # v1.5.0-beta hotfix7: split socket-broken from
                # empty-colours. get_colors() now re-raises OSError /
                # OpenRGBError on real wire problems so we trigger
                # reconnect; a returned empty list is a legitimate
                # "device reports no colours" (hardware-effect mode,
                # mid-mode-switch, …) — keep polling at full rate
                # without burning backoff cycles.
                try:
                    colors = client.get_colors(device_index)
                except (OSError, _OpenRGBError) as e:
                    self._last_error = f"{host}:{port} dev{device_index}: {e}"
                    any_failure = True
                    continue
                if not colors:
                    # Push black so the wallpaper visibly reflects the
                    # "OpenRGB device is in a mode we can't read" state
                    # instead of freezing on the last-known colour. No
                    # backoff escalation — the connection is healthy.
                    frame = flat_color_to_sr_frame(screen, (0, 0, 0))
                    self.source_mgr.emit_threadsafe(screen, frame, "openrgb")
                    continue
                # Average all LEDs of the device so per-LED variations
                # don't dominate the wallpaper glow. The user picked the
                # device, not the specific LED — averaging is the
                # least-surprising default. (A future enhancement could
                # add a "specific LED" mode in source_config.)
                n = len(colors)
                r_sum = sum(c[0] for c in colors)
                g_sum = sum(c[1] for c in colors)
                b_sum = sum(c[2] for c in colors)
                avg = (r_sum // n, g_sum // n, b_sum // n)
                frame = flat_color_to_sr_frame(screen, avg)
                self.source_mgr.emit_threadsafe(screen, frame, "openrgb")
            if any_failure:
                # Close clients that lost their connections so the next
                # tick can rebuild.
                for key, c in list(self._clients.items()):
                    if not getattr(c, "connected", False):
                        del self._clients[key]
                if self._stop.wait(backoff):
                    return
                backoff = min(30.0, backoff * 1.5)
                continue
            backoff = 2.0
            if self._stop.wait(self.POLL_INTERVAL_S):
                return
