"""sACN / E1.31 input and output."""

from __future__ import annotations

import threading
import time

from .sources import flat_color_to_sr_frame


# v1.5.0: sACN/E1.31 codec — used both by the outbound emitter (parallel
# to OpenRGB-output) and the inbound source manager (lets users drive
# the wallpaper glow from any sACN sender on their network). Wrapped
# in a try/except mirror of openrgb_client above so a missing module
# downgrades the feature gracefully instead of crashing the bridge.
try:
    import sacn_codec as _sacn
except Exception as _e:
    _sacn = None
    print(f"[sacn] codec module load failed: {_e}")


# ============================================================================
# sACN/E1.31 input manager — drives the wallpaper from a multicast universe
# ============================================================================

class SacnInputManager:
    """v1.5.0-beta: listen on the E1.31 multicast group(s) for every
    screen the user has switched onto the sACN source, and feed the
    first three DMX channels of each universe (R, G, B) into the
    wallpaper. Joins one multicast group per unique universe; bind
    once on UDP port 5568 with SO_REUSEADDR so other sACN tools on
    the same host (testers, monitors) keep working alongside us."""

    # E1.31 senders re-announce universes every ~10 s. Catalogue
    # entries that haven't been refreshed for 3× that window are
    # considered stale (sender went offline) and dropped.
    _DISCOVERY_STALE_S = 35.0

    def __init__(self, bridge_runtime, source_mgr):
        self.bridge = bridge_runtime
        self.source_mgr = source_mgr
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sock = None
        self._joined_groups: set[int] = set()
        self._last_seq_by_universe: dict[int, int] = {}
        self._last_error: str = ""
        self._last_rx_ts: float = 0.0
        self._rx_count: int = 0
        # v1.5.0-beta sACN discovery: passively listen on
        # 239.255.250.214 for E1.31 Universe Discovery packets.
        # Catalogue keyed by hex(CID) so a single sender announcing
        # multiple universes shows up as one entry. Surfaced via
        # /api/v1/sacn/discovered + /sacn-discovery for the
        # Configurator's universe pick-list.
        self._discovered: dict[str, dict] = {}
        self._discovery_joined = False

    def start(self) -> None:
        if _sacn is None:
            print("[sacn-in] codec unavailable — input disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="sacn-input")
        self._thread.start()
        print("[sacn-in] input manager started")

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try: self._sock.close()
            except Exception: pass

    def get_status(self) -> dict:
        return {
            "available":   _sacn is not None,
            "lastError":   self._last_error,
            "lastRxTs":    self._last_rx_ts,
            "rxCount":     self._rx_count,
            "joined":      sorted(self._joined_groups),
            "discovered":  self.get_discovered(),
        }

    def get_discovered(self) -> list:
        """v1.5.0-beta sACN discovery: list of {cid, sourceName,
        universes, lastSeen} for every sender currently announcing
        on the network. Stale entries (>35 s without a re-announce)
        are pruned on read."""
        now = time.time()
        out: list = []
        for cid_hex, entry in list(self._discovered.items()):
            if now - entry.get("lastSeen", 0) > self._DISCOVERY_STALE_S:
                del self._discovered[cid_hex]
                continue
            out.append({
                "cid":        cid_hex,
                "sourceName": entry.get("sourceName") or "",
                "universes":  sorted(entry.get("universes") or []),
                "lastSeen":   entry.get("lastSeen"),
            })
        # Deterministic ordering by source name for stable UI render.
        out.sort(key=lambda e: (e["sourceName"], e["cid"]))
        return out

    def _wanted_universes(self) -> dict[int, int]:
        """{universe -> screen} for every sACN-typed screen. If two
        screens point at the same universe the later wins (Configurator
        prevents this in normal use)."""
        out: dict[int, int] = {}
        try:
            sources = self.bridge.config.get("sources") or {}
            sc = max(1, int(self.bridge.config.get("screenCount") or 1))
            for n in range(sc):
                src = sources.get(str(n)) or {}
                if isinstance(src, dict) and src.get("type") == "sacn":
                    try:
                        u = int(src.get("universe") or 0)
                    except (TypeError, ValueError):
                        u = 0
                    if 1 <= u <= 63999:
                        out[u] = n
        except Exception:
            pass
        return out

    def _ensure_socket(self) -> bool:
        if self._sock is not None:
            return True
        try:
            import socket as _sock
            s = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
            s.setsockopt(_sock.SOL_SOCKET, _sock.SO_REUSEADDR, 1)
            # SO_REUSEPORT isn't available on Windows < some recent
            # build; SO_REUSEADDR is enough for the multicast-share
            # case we care about.
            s.bind(("", _sacn.E131_PORT))
            s.settimeout(0.5)
            self._sock = s
            # Membership state belongs to the old socket — reset so
            # `_ensure_discovery_membership` + `_sync_memberships`
            # re-join cleanly on the new one.
            self._discovery_joined = False
            self._joined_groups.clear()
            return True
        except OSError as e:
            self._last_error = f"bind failed: {e}"
            return False

    def _ensure_discovery_membership(self) -> None:
        """Join the fixed E1.31 Universe Discovery multicast group
        (239.255.250.214) once per socket lifetime. Senders announce
        their universe lists there at ~10 s intervals; we passively
        record what we see and surface it to the Configurator's
        universe pick-list."""
        if self._discovery_joined or self._sock is None:
            return
        try:
            _sacn.join_multicast_group(
                self._sock, _sacn.DISCOVERY_MULTICAST_GROUP)
            self._discovery_joined = True
            print(f"[sacn-in] joined discovery group "
                  f"({_sacn.DISCOVERY_MULTICAST_GROUP})")
        except (OSError, ValueError) as e:
            self._last_error = f"discovery join: {e}"

    def _ingest_discovery(self, data: bytes) -> bool:
        """Try parsing `data` as a Universe Discovery packet. Returns
        True on a successful parse (caller skips the data-packet
        path), False on anything else."""
        info = _sacn.parse_e131_universe_discovery(data)
        if info is None:
            return False
        cid_hex = info["cid"].hex()
        entry = self._discovered.get(cid_hex)
        if entry is None:
            entry = {"sourceName": info["sourceName"],
                     "universes": set(), "lastSeen": time.time()}
            self._discovered[cid_hex] = entry
        # Universe-discovery packets can be paginated when the sender
        # has more universes than fit in one packet; the universe
        # union across pages from one CID gives the full list. We
        # don't track per-page state — instead we just keep adding +
        # the stale-entry sweep drops senders that go silent.
        entry["sourceName"] = info["sourceName"]
        entry["universes"].update(info["universes"])
        entry["lastSeen"] = time.time()
        return True

    def _sync_memberships(self, wanted: dict[int, int]) -> None:
        if self._sock is None:
            return
        want_groups = set(wanted.keys())
        # Join new groups.
        for u in want_groups - self._joined_groups:
            try:
                group = _sacn.multicast_group_for(u)
                _sacn.join_multicast_group(self._sock, group)
                self._joined_groups.add(u)
                print(f"[sacn-in] joined universe {u} ({group})")
            except (OSError, ValueError) as e:
                self._last_error = f"join {u}: {e}"
        # Drop groups we no longer want.
        for u in self._joined_groups - want_groups:
            try:
                import socket as _sock
                group = _sacn.multicast_group_for(u)
                mreq = _sock.inet_aton(group) + _sock.inet_aton("0.0.0.0")
                self._sock.setsockopt(_sock.IPPROTO_IP,
                                       _sock.IP_DROP_MEMBERSHIP, mreq)
                print(f"[sacn-in] left universe {u}")
            except (OSError, ValueError):
                pass
        self._joined_groups &= want_groups

    def _run(self) -> None:
        last_sync = 0.0
        while not self._stop.is_set():
            wanted = self._wanted_universes()
            # v1.5.0-beta sACN discovery: also bind the socket when no
            # sACN source is wired so the discovery group can still be
            # populated (the Configurator pre-shows discovered senders
            # before the user picks one). Discovery-only mode joins
            # ONLY the discovery group; data groups stay closed.
            if not wanted:
                # Discovery mode: ensure socket + discovery membership,
                # idle on recv.
                if not self._ensure_socket():
                    if self._stop.wait(2.0):
                        return
                    continue
                self._ensure_discovery_membership()
                if self._joined_groups:
                    # Drop any data-group memberships left over.
                    self._sync_memberships({})
                try:
                    data, _addr = self._sock.recvfrom(1500)
                except (TimeoutError, OSError):
                    continue
                self._ingest_discovery(data)
                continue
            if not self._ensure_socket():
                if self._stop.wait(2.0):
                    return
                continue
            self._ensure_discovery_membership()
            # Re-sync memberships ~every second; cheap.
            now = time.monotonic()
            if now - last_sync > 1.0:
                self._sync_memberships(wanted)
                last_sync = now
            try:
                data, _addr = self._sock.recvfrom(1500)
            except (TimeoutError, OSError):
                continue
            # Try discovery parse first — cheap, returns None on
            # any non-discovery packet, so the data-packet path runs
            # next without overhead.
            if self._ingest_discovery(data):
                continue
            pkt = _sacn.parse_e131(data)
            if pkt is None:
                continue
            u = pkt["universe"]
            screen = wanted.get(u)
            if screen is None:
                continue
            # Sequence-number jitter: drop packets that arrive
            # older than the last seen one. E1.31 senders are
            # SHOULD-compliant about monotonic sequences but
            # networks reorder; the wallpaper page would jitter
            # if we accepted stale frames.
            prev = self._last_seq_by_universe.get(u, -1)
            seq = pkt["sequence"]
            if prev != -1 and ((seq - prev) % 256) > 128:
                # treat as out-of-order, drop
                continue
            self._last_seq_by_universe[u] = seq
            dmx = pkt["dmx"]
            if len(dmx) < 3:
                continue
            rgb = (dmx[0], dmx[1], dmx[2])
            frame = flat_color_to_sr_frame(screen, rgb)
            self.source_mgr.emit_threadsafe(screen, frame, "sacn")
            self._rx_count += 1
            self._last_rx_ts = time.time()


# ============================================================================
# sACN/E1.31 output emitter — parallel to OpenRgbOutputManager
# ============================================================================

class SacnOutputManager:
    """v1.5.0-beta: emit E1.31 DATA packets carrying the per-screen
    averaged glow colour to one universe per screen. Registered as a
    broadcaster frame-tap (same hook as OpenRgbOutputManager) so we
    pick up exactly the same colour stream the wallpaper page sees.

    The actual UDP TX runs on its own worker thread at 30 Hz so a
    chatty multicast destination can never stall the asyncio loop."""

    PUSH_INTERVAL_S = 1.0 / 30.0

    def __init__(self, bridge_runtime):
        self.bridge = bridge_runtime
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sock = None
        # screen → averaged (r, g, b) updated by on_frame
        self._latest_color: dict[int, tuple] = {}
        # universe → sequence counter (rolls mod 256)
        self._seq: dict[int, int] = {}
        self._last_error: str = ""
        self._tx_count: int = 0

    def start(self) -> None:
        if _sacn is None:
            print("[sacn-out] codec unavailable — output disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="sacn-output")
        self._thread.start()
        print("[sacn-out] output manager started (will emit on demand)")

    def stop(self) -> None:
        self._stop.set()

    def get_status(self) -> dict:
        return {
            "available":  _sacn is not None,
            "enabled":    self._is_enabled(),
            "lastError":  self._last_error,
            "txCount":    self._tx_count,
            "universes":  dict(self._cfg().get("universes") or {}),
        }

    def on_frame(self, screen: int, payload: bytes) -> None:
        """Frame-tap. Same averaging as OpenRgbOutputManager.on_frame —
        we deliberately don't share state because a future enhancement
        could let each output have its own source-screen selection."""
        if not self._is_enabled():
            return
        if len(payload) < 7:
            return
        w = (payload[3] << 8) | payload[4]
        h = (payload[5] << 8) | payload[6]
        total = w * h
        if total <= 0:
            return
        data = payload[7:]
        if len(data) < total * 3:
            return
        r_sum = g_sum = b_sum = 0
        off = 0
        for _ in range(total):
            r_sum += data[off]
            g_sum += data[off + 1]
            b_sum += data[off + 2]
            off += 3
        self._latest_color[screen] = (
            r_sum // total, g_sum // total, b_sum // total)

    # ── config helpers ─────────────────────────────────────────────────

    def _cfg(self) -> dict:
        try:
            with self.bridge.config_lock:
                return dict(self.bridge.config.get("sacnOutput") or {})
        except Exception:
            return {}

    def _is_enabled(self) -> bool:
        return bool(self._cfg().get("enabled", False))

    # ── worker loop ────────────────────────────────────────────────────

    def _ensure_socket(self) -> bool:
        if self._sock is not None:
            return True
        try:
            self._sock = _sacn.make_multicast_sender_socket()
            return True
        except OSError as e:
            self._last_error = f"socket: {e}"
            return False

    def _run(self) -> None:
        backoff = 2.0
        while not self._stop.is_set():
            if not self._is_enabled():
                if self._sock is not None:
                    try: self._sock.close()
                    except Exception: pass
                    self._sock = None
                if self._stop.wait(1.0):
                    return
                backoff = 2.0
                continue
            if not self._ensure_socket():
                if self._stop.wait(backoff):
                    return
                backoff = min(30.0, backoff * 1.5)
                continue
            backoff = 2.0
            cfg = self._cfg()
            destination = str(cfg.get("destination") or "multicast")
            unicast_host = str(cfg.get("unicastHost") or "")
            try:
                priority = max(0, min(200, int(cfg.get("priority") or 100)))
            except (TypeError, ValueError):
                priority = 100
            universes = cfg.get("universes") or {}
            try:
                screen_count = max(1, int(self.bridge.config.get("screenCount") or 1))
            except Exception:
                screen_count = 1
            tx_failed = False
            for n in range(screen_count):
                try:
                    universe = int(universes.get(str(n)) or 0)
                except (TypeError, ValueError):
                    universe = 0
                if not 1 <= universe <= 63999:
                    continue
                color = self._latest_color.get(n, (0, 0, 0))
                # First three DMX slots = R, G, B. Pad to 6 slots so
                # receivers that expect at least one full RGB triplet
                # plus zeros (some hardware quirks) stay happy.
                dmx = bytes((color[0], color[1], color[2], 0, 0, 0))
                seq = self._seq.get(universe, 0)
                try:
                    pkt = _sacn.pack_e131(
                        universe, dmx, sequence=seq, priority=priority)
                except (ValueError, OSError) as e:
                    self._last_error = f"pack {universe}: {e}"
                    continue
                try:
                    if destination == "unicast" and unicast_host:
                        target = (unicast_host, _sacn.E131_PORT)
                    else:
                        target = (
                            _sacn.multicast_group_for(universe),
                            _sacn.E131_PORT)
                    self._sock.sendto(pkt, target)
                    self._tx_count += 1
                except (OSError, ValueError) as e:
                    self._last_error = f"send {universe}: {e}"
                    tx_failed = True
                self._seq[universe] = (seq + 1) & 0xff
            if tx_failed:
                try: self._sock.close()
                except Exception: pass
                self._sock = None
                if self._stop.wait(1.0):
                    return
                continue
            if self._stop.wait(self.PUSH_INTERVAL_S):
                return
