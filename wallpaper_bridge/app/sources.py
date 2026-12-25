"""Glow input: the UDP receiver and the switch between sources."""

from __future__ import annotations

import asyncio
import struct

from .bridge_settings import SOURCE_TYPES
from .broadcaster import Broadcaster
from .schema import N_SCREENS


class UdpReceiver(asyncio.DatagramProtocol):
    """Accepts two wire formats from the SignalRGB plugin:

      • Single-packet  "SR" — original 7-byte header + full RGB payload.
                       Forwarded verbatim. Used when the frame fits in
                       SignalRGB's per-packet UDP cap (≤ 36×36).
      • Chunked        "SC" — 12-byte header carrying frameId/chunkIdx/
                       chunkCount/dims/pixelOffset. Bridge buffers chunks
                       per (screen, frameId) and only forwards once every
                       chunk has arrived. Stale partials (different frameId
                       or older than 200 ms) are evicted lazily as new
                       chunks come in.
    """

    # Partials keyed by (screen, frameId). Each entry tracks dims, expected
    # chunk count, the RGB bytes accumulator, and the per-chunk arrival
    # bitmap so we know when reassembly is complete.
    _STALE_AFTER_S = 0.2
    # Unchanged pictures arrive once a second, so a window is at most ~2 s
    # old while someone is sending. Older than this: the sender is gone.
    _FPS_STALE_S = 3.0

    def __init__(self, broadcaster: Broadcaster,
                 source_mgr: "SourceManager",
                 loop: asyncio.AbstractEventLoop):
        self.broadcaster = broadcaster
        # v1.5.0-beta: every dispatch funnels through SourceManager so
        # the user's per-screen source pick (SignalRGB vs OpenRGB vs
        # sACN) gates whether the frame actually reaches the wallpaper.
        # Pause / has_clients gates stay on the broadcaster — they're
        # cheaper than re-checking config on every datagram and the
        # SourceManager is a no-op for screens still on SignalRGB.
        self.source_mgr = source_mgr
        self.loop = loop
        self.count = 0
        self.warned_bad = 0
        self.partials: dict[tuple[int, int], dict] = {}
        self._chunk_count = 0
        # v1.2.12: rolling per-screen UDP arrival rate. Used to surface
        # the SignalRGB plugin's actual send rate in the Configurator
        # ("Plugin is sending at ~165 fps") so users can pick a frameRate
        # cap that makes sense for their workload. Sampled by counting
        # frames inside a 1 s sliding window per screen — cheap, no
        # background thread.
        self._fps_window_start_per_screen: dict[int, float] = {}
        self._fps_counter_per_screen: dict[int, int] = {}
        self._fps_measured_per_screen: dict[int, float] = {}

    def _bump_fps(self, screen: int) -> None:
        """Account one inbound frame for `screen` and slide the 1 s
        window forward when it expires."""
        now = self.loop.time()
        start = self._fps_window_start_per_screen.get(screen, 0.0)
        if now - start >= self._FPS_STALE_S:
            # First frame after a break; the old count says nothing.
            self._fps_measured_per_screen[screen] = 0.0
            self._fps_counter_per_screen[screen] = 1
            self._fps_window_start_per_screen[screen] = now
        elif now - start >= 1.0:
            # Window closed — commit the count as the measured rate
            # and reset for the next second.
            self._fps_measured_per_screen[screen] = float(
                self._fps_counter_per_screen.get(screen, 0))
            self._fps_counter_per_screen[screen] = 1
            self._fps_window_start_per_screen[screen] = now
        else:
            self._fps_counter_per_screen[screen] = \
                self._fps_counter_per_screen.get(screen, 0) + 1

    def get_measured_fps(self, screen: int) -> float:
        """Most recent fully-sampled 1 s frame rate for `screen`.
        Returns 0.0 until the first window closes, and again once
        nothing has arrived for a few seconds."""
        start = self._fps_window_start_per_screen.get(screen)
        if start is None or self.loop.time() - start > self._FPS_STALE_S:
            return 0.0
        return self._fps_measured_per_screen.get(screen, 0.0)

    def datagram_received(self, data: bytes, addr):
        if len(data) < 7 or data[0] != 0x53:
            if self.warned_bad < 3:
                self.warned_bad += 1
                print(f"[udp] malformed datagram from {addr}: len={len(data)} head={data[:8].hex()}")
            return
        # v1.2.7: short-circuit before any broadcaster work if the
        # bridge is paused (tray / fullscreen) or no client is
        # listening on this screen. The SignalRGB plugin keeps
        # sending at 60+ Hz × N screens regardless of whether anyone
        # is consuming the data — and prior versions still ran the
        # full encode/task-creation path for each packet, which over
        # ~12 h showed up as ~23 % CPU + a steadily growing Python
        # heap from the per-frame bytes allocations. Doing this gate
        # in datagram_received (sync, on the loop's selector thread)
        # avoids spinning up an asyncio.Task per dropped frame.
        magic1 = data[1]
        screen_hint = data[2] if len(data) >= 3 else 0
        try:
            if self.broadcaster.get_paused():
                return
        except Exception:
            pass
        if not self.broadcaster.has_clients_for(screen_hint):
            return
        if magic1 == 0x52:           # 'R' — original single-packet frame
            screen = data[2]
            self.count += 1
            self._bump_fps(screen)
            # v2.4.3: throttled from every 600 frames — see the matching
            # note on the chunked path below. Same message, same flood.
            if self.count == 1 or self.count % 30000 == 0:
                print(f"[udp] {self.count} single-packet frames "
                      f"(last: screen={screen}, {len(data)} bytes)")
            self.source_mgr.emit_udp(screen, data)
            return
        if magic1 == 0x43:           # 'C' — chunked frame
            # _bump_fps fires once per assembled frame inside
            # _handle_chunked, not once per chunk — see the success
            # branch there.
            self._handle_chunked(data, addr)
            return
        if self.warned_bad < 3:
            self.warned_bad += 1
            print(f"[udp] unknown magic from {addr}: head={data[:4].hex()}")

    def _handle_chunked(self, data: bytes, addr):
        if len(data) < 12:
            return
        screen      = data[2]
        frame_id    = data[3]
        chunk_idx   = data[4]
        chunk_count = data[5]
        w = (data[6]  << 8) | data[7]
        h = (data[8]  << 8) | data[9]
        pixel_off = (data[10] << 8) | data[11]
        payload   = data[12:]
        expected_payload_bytes = len(payload)
        if chunk_count == 0 or chunk_idx >= chunk_count:
            return
        if w * h <= 0 or w * h > 1 << 18:        # sanity ceiling (~262 K pixels)
            return
        key = (screen, frame_id)
        part = self.partials.get(key)
        # Different (screen, frameId) → fresh entry. We also evict any other
        # partials for this screen whose frame_id differs and that's older
        # than STALE_AFTER_S: out-of-order packets after a frame switch
        # would otherwise pile up.
        now = self.loop.time()
        if part is None:
            # Allocate the assembled RGB buffer up front
            try:
                part = {
                    "w": w, "h": h,
                    "count": chunk_count,
                    "rgb": bytearray(w * h * 3),
                    "got": [False] * chunk_count,
                    "got_count": 0,
                    "started": now,
                }
            except (MemoryError, OverflowError):
                return
            self.partials[key] = part
            self._evict_stale(now, exclude=key)
        # Sanity: dims must match the partial. If a misbehaving sender
        # changes dims mid-frame we drop the whole partial and start over.
        if part["w"] != w or part["h"] != h or part["count"] != chunk_count:
            del self.partials[key]
            return
        # Bounds-check the payload against the partial's RGB buffer.
        rgb_off = pixel_off * 3
        if rgb_off + expected_payload_bytes > len(part["rgb"]):
            del self.partials[key]
            return
        if part["got"][chunk_idx]:
            return                                # duplicate chunk — ignore
        part["rgb"][rgb_off:rgb_off + expected_payload_bytes] = payload
        part["got"][chunk_idx] = True
        part["got_count"] += 1
        self._chunk_count += 1
        if part["got_count"] >= chunk_count:
            # Reassembled — synthesise an SR frame so downstream code stays
            # unchanged. 7-byte header + the RGB blob we just filled.
            frame = bytearray(7 + len(part["rgb"]))
            frame[0] = 0x53; frame[1] = 0x52
            frame[2] = screen
            frame[3] = (w >> 8) & 0xff; frame[4] = w & 0xff
            frame[5] = (h >> 8) & 0xff; frame[6] = h & 0xff
            frame[7:] = part["rgb"]
            del self.partials[key]
            self.count += 1
            self._bump_fps(screen)
            # v2.4.3: this line used to fire every 600 frames — at 30-60 Hz
            # that's every ~10-20 s, and it accounted for ~95 % of the
            # rotating log. A diagnostics bundle from a machine that had
            # been up overnight contained 46 267 copies of it and had
            # rolled almost everything else out of the 4 MiB ringbuffer,
            # including the client counts that eventually identified the
            # bug. Keep the first (proves the chunked path works at all)
            # and then one every 30 000 frames as a liveness marker.
            if self.count == 1 or self.count % 30000 == 0:
                print(f"[udp] {self.count} chunked frames assembled "
                      f"(last: screen={screen}, {w}x{h}, {chunk_count} chunks)")
            self.source_mgr.emit_udp(screen, bytes(frame))

    def _evict_stale(self, now: float, exclude: tuple[int, int] | None = None):
        for k, p in list(self.partials.items()):
            if k == exclude:
                continue
            if now - p["started"] > self._STALE_AFTER_S:
                del self.partials[k]


# ============================================================================
# Bridge thread — owns the asyncio loop
# ============================================================================

class SourceManager:
    """v1.5.0-beta: routes incoming colour frames from multiple sources
    (SignalRGB UDP plugin, OpenRGB polled device, sACN/E1.31 universe)
    to the broadcaster, gated by per-screen source config.

    Every input — `UdpReceiver` for SignalRGB, `OpenRgbInputManager`
    for OpenRGB polling, `SacnInputManager` for sACN — funnels through
    `emit()` (loop thread) or `emit_threadsafe()` (worker thread).
    The manager looks up the configured source type for that screen
    and drops the frame if it doesn't match, so a still-running
    SignalRGB plugin can't fight an OpenRGB-as-source screen.

    Polled sources (OpenRGB / sACN) build short SR-format frames (a
    4×4 grid of the picked colour) via `flat_color_to_sr_frame()` so
    downstream Broadcaster / frame-tap code doesn't need to care that
    the data didn't originate from a SignalRGB UDP datagram."""

    def __init__(self, bridge_runtime, broadcaster):
        self.bridge = bridge_runtime
        self.broadcaster = broadcaster

    # ── config lookup ──────────────────────────────────────────────────

    def configured_source(self, screen: int) -> str:
        """Returns the source type currently selected for `screen`,
        falling back to "signalrgb" on any config oddity. Cheap +
        lock-free: the config dict is set up by the loader and only
        rewritten as a whole on settings updates, so a stale read
        just costs one wasted dispatch."""
        try:
            sources = self.bridge.config.get("sources") or {}
            src = sources.get(str(screen)) or {}
            t = src.get("type")
            if t in SOURCE_TYPES:
                return t
        except Exception:
            pass
        return "signalrgb"

    def source_config(self, screen: int) -> dict:
        try:
            sources = self.bridge.config.get("sources") or {}
            src = sources.get(str(screen))
            return dict(src) if isinstance(src, dict) else {}
        except Exception:
            return {}

    # ── emit (called by the various sources) ───────────────────────────

    def emit_udp(self, screen: int, payload: bytes) -> None:
        """A frame from the UDP port. The SignalRGB plugin and Glimmer
        send the same format. A screen set to "signalrgb" shows whatever
        arrives; one set to "glimmer" only what Glimmer sends."""
        if self.configured_source(screen) == "glimmer":
            gl = getattr(self.bridge, "glimmer", None)
            if gl is None or not gl.is_sending():
                return
            self.emit(screen, payload, "glimmer")
        else:
            self.emit(screen, payload, "signalrgb")

    def emit(self, screen: int, payload: bytes, source: str) -> None:
        """Loop-thread variant. Caller is on the asyncio thread (used
        by UdpReceiver from datagram_received)."""
        if self.configured_source(screen) != source:
            return
        loop = self.broadcaster.loop
        loop.create_task(self.broadcaster.broadcast_frame(screen, payload))

    def emit_threadsafe(self, screen: int, payload: bytes,
                         source: str) -> None:
        """Worker-thread variant. Hops to the asyncio loop via
        `run_coroutine_threadsafe`. Used by OpenRgbInputManager /
        SacnInputManager — both run in their own daemon threads."""
        if self.configured_source(screen) != source:
            return
        try:
            asyncio.run_coroutine_threadsafe(
                self.broadcaster.broadcast_frame(screen, payload),
                self.broadcaster.loop)
        except Exception as e:
            print(f"[source] emit_threadsafe failed: {e}")

    # ── status (for /sources/status HTTP endpoint) ─────────────────────

    def get_status(self) -> dict:
        """Snapshot of per-screen source types for the Configurator."""
        try:
            sc = max(1, int(self.bridge.config.get("screenCount") or 1))
        except Exception:
            sc = 1
        return {
            "screenCount": sc,
            "sources": {
                str(n): {
                    "type":   self.configured_source(n),
                    "config": self.source_config(n),
                }
                for n in range(N_SCREENS)
            },
        }


def flat_color_to_sr_frame(screen: int,
                            rgb: tuple[int, int, int],
                            grid_size: int = 4) -> bytes:
    """v1.5.0-beta: synthesise a SignalRGB-format wire frame from a
    single colour. Used by the polled / inbound sources so the rest of
    the pipeline (Broadcaster, wallpaper page) doesn't need a separate
    code path. A 4×4 grid is plenty for the wallpaper's blur kernel
    and keeps the WS payload at 55 bytes."""
    w = h = max(1, int(grid_size))
    r = int(rgb[0]) & 0xff
    g = int(rgb[1]) & 0xff
    b = int(rgb[2]) & 0xff
    header = struct.pack(">BBBHH", 0x53, 0x52, screen & 0xff, w, h)
    return header + bytes((r, g, b)) * (w * h)
