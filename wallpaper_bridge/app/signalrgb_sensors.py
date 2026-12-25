"""Sensors read from SignalRGB itself, and the choice between sensor sources."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import select
import socket
import struct
import threading
import time

from .env import psutil
from .wire import WS_GUID


# ============================================================================
# Update checker
# ============================================================================

# v2.7.0-beta.6: how long the wallpaper must stay paused before the
# SignalRGB sensor reader disconnects (see SignalRgbWebPipePoller).
SIGNALRGB_SENSOR_PAUSE_GRACE_S = 60.0


_SIGNALRGB_APP_VER_RE = re.compile(r"[\\/]app-(\d+(?:\.\d+)+)[\\/]", re.I)


def _is_signalrgb_process(name: str) -> bool:
    """SignalRGB itself: not this bridge or its installer, whose names
    contain it too, and not its service, which runs without the app."""
    name = (name or "").lower()
    return "signalrgb" in name and not name.startswith(
        ("signalrgbbridge", "signalrgbwallpaper", "signalrgbservice"))


def _signalrgb_process_info() -> tuple[bool, str]:
    """(running, version). Version comes from the install path
    (`...\\VortxEngine\\app-2.5.80\\...`) and is display-only: whether the
    sensor interface works is decided by probing it, never by comparing
    version numbers, because we do not know the exact first version that
    shipped it and its shape may change again."""
    if psutil is None:
        return False, ""
    running, version = False, ""
    try:
        for p in psutil.process_iter(["name", "exe"]):
            if not _is_signalrgb_process(p.info.get("name")):
                continue
            running = True
            m = _SIGNALRGB_APP_VER_RE.search(p.info.get("exe") or "")
            if m:
                version = m.group(1)
                break
    except Exception:
        pass
    return running, version


class _WebPipeIncompatible(Exception):
    """The port answered, but not with a sensor interface we understand."""


class SignalRgbWebPipePoller:
    """Reads hardware sensors from SignalRGB's WebPipe.

    v2.6.0. SignalRGB measures CPU/GPU temperatures, loads, clocks, fans,
    pump and liquid temperature itself and exposes them on an internal,
    undocumented WebSocket (`ws://127.0.0.1:16036`, Qt QWebChannel
    protocol, no login, reading works without Pro). Before this the only
    hardware source was LibreHardwareMonitor, a second app the user had
    to install, start and configure.

    Only recent SignalRGB versions have it, so availability is PROBED
    and reported as a state the Configurator can explain:

        online          sensors arriving
        monitoring_off  interface present, Settings -> Monitoring is off
        incompatible    port answers, but not with an interface we know
        unavailable     nothing listening while SignalRGB runs (too old)
        not_running     nothing listening, SignalRGB is not running
        idle            not polled (no sensor widget placed yet)
        paused          disconnected while the wallpaper is paused

    Strictly read-only. The WebPipe accepts writes from any local process
    without authentication (macros, fan curves, effects); this class
    never sends anything but init, idle and -- in single mode -- the
    read-only getter `monitor.getValueByName`.

    v2.7.0-beta.7, two modes (Configurator: System -> More settings):

        single  (default) one init per SignalRGB session for the catalogue
                and the method index, then a SEPARATE connection without
                init that asks only for the sensors placed widgets use,
                once a second. Measured: no unsolicited traffic on that
                connection and no measurable SignalRGB CPU (3.85 % vs
                3.83 / 3.87 % baseline), against ~0.5 % for a full reader.
        full    init, then drain every update (~375 KB/s, all sensors).

    Single falls back to full when SignalRGB has no getValueByName, or
    when a wanted sensor's name is not unique on this PC (two "CPU Fan"):
    the getter addresses by name and could answer for the wrong one.

    The init reply is ~9 MB in many fragments and contains the `user`
    object (e-mail, uid). Only `monitor` is kept; everything else is
    dropped unread, and nothing from the reply is ever logged.

    Same shape as HwMonPoller: one daemon thread, a lock-guarded snapshot
    keyed `path -> {value, raw, unit, min, max, source}`, so the existing
    hardware-sensor widget and picker read both sources without knowing
    which is which.
    """

    HOST = "127.0.0.1"
    PORT = 16036
    PREFIX = "SignalRGB"
    CONNECT_TIMEOUT_S = 2.0
    READ_TIMEOUT_S = 10.0
    # A missing interface does not appear by itself; checking every
    # second would just be a connect storm against a closed port.
    RETRY_INTERVAL_S = 30.0
    MONITORING_OFF_RETRY_S = 15.0
    FRESH_S = 5.0
    MAX_MESSAGE_BYTES = 64 * 1024 * 1024

    _UNITS = {"c": "°C", "rpm": "RPM", "mhz": "MHz", "mb": "MB",
              "gb": "GB", "kb": "KB"}

    SINGLE_INTERVAL_S = 1.0

    def __init__(self, should_poll=None, port: int | None = None,
                 process_info=None, suspend=None, mode=None, wanted=None):
        self._should_poll = should_poll
        # v2.7.0-beta.7: "single" | "full" (callable, read every round)
        # and the set of SignalRGB sensor paths placed widgets need.
        self._mode_fn = mode
        self._wanted_fn = wanted
        self._by_name_idx = None      # method index, from the init reply
        self._catalog_ok = False      # catalogue loaded this SignalRGB session
        self._effective_mode = ""     # decided on the first session
        self._fallback = ""
        self._pump_for = "full"       # "full" (user's choice) | "fallback"
        self._pump_check_ts = 0.0
        # v2.7.0-beta.6: True while the wallpaper has been paused for a
        # while (fullscreen game, manual pause). A connected reader costs
        # SignalRGB ~0.5 % of the whole CPU even when it sends no idle --
        # measured: the server keeps serialising and queues the backlog --
        # so the only saving is to disconnect.
        self._suspend = suspend
        self._port = int(port) if port else self.PORT
        self._process_info = process_info or _signalrgb_process_info
        self._stop = threading.Event()
        self._lock = threading.Lock()
        # Only one connection at a time: the background loop and the
        # picker's one-shot probe must never both pull a 9 MB init.
        self._session_lock = threading.Lock()
        self._sensors: dict[str, dict] = {}     # QObject id -> fields
        self._paths: dict[str, str] = {}        # QObject id -> path
        self._prop_names: dict[str, str] = {}   # property index -> name
        self._monitor_idx: dict[str, str] = {}  # monitor prop index -> name
        self._state = "idle"
        self._last_ok_ts = 0.0
        self._last_error = ""
        self._last_attempt_ts = 0.0
        self._next_attempt_ts = 0.0
        self._version = ""

    # ── public ────────────────────────────────────────────────────────
    def start(self):
        threading.Thread(target=self._run, daemon=True,
                         name="signalrgb-sensors").start()

    def stop(self):
        self._stop.set()

    def get_snapshot(self) -> dict:
        with self._lock:
            if self._state != "online":
                return {}
            out = {}
            for oid, s in self._sensors.items():
                path = self._paths.get(oid)
                val = s.get("value")
                if not path or not isinstance(val, (int, float)) or isinstance(val, bool):
                    continue
                out[path] = {
                    "value":  round(float(val), 2),
                    "raw":    str(s.get("valueStr") or ""),
                    "unit":   self._norm_unit(s.get("unit")),
                    "min":    s.get("min"),
                    "max":    s.get("max"),
                    "source": "signalrgb",
                }
            return out

    def get_status(self) -> dict:
        with self._lock:
            online = self._state == "online" and \
                     (time.time() - self._last_ok_ts) < 30
            return {
                "state":       self._state,
                "online":      online,
                "sensorCount": len(self._paths) if online else 0,
                "lastError":   self._last_error,
                "lastOkTs":    int(self._last_ok_ts * 1000),
                "version":     self._version,
                "mode":        self._effective_mode,
                "fallback":    self._fallback,
            }

    def probe_if_stale(self) -> None:
        """One-shot read for the Configurator's sensor picker.

        The background loop only runs while a sensor widget is placed, so
        without this the picker would be empty exactly when someone opens
        it to place their first one. Blocking -- call from an executor.
        """
        with self._lock:
            fresh = self._state == "online" and \
                    (time.time() - self._last_ok_ts) < self.FRESH_S
            recent = (time.time() - self._last_attempt_ts) < self.FRESH_S
        if fresh or recent:
            return
        if not self._session_lock.acquire(blocking=False):
            return          # the background loop is connected right now
        try:
            self._session(one_shot=True)
        except Exception as e:
            self._fail(e)
        finally:
            self._session_lock.release()

    # ── loop ──────────────────────────────────────────────────────────
    def _gate(self) -> bool:
        try:
            return self._should_poll() if self._should_poll else True
        except Exception:
            return True

    def _suspended(self) -> bool:
        try:
            return bool(self._suspend()) if self._suspend else False
        except Exception:
            return False

    def _mode(self) -> str:
        try:
            m = self._mode_fn() if self._mode_fn else "full"
        except Exception:
            m = "full"
        return m if m in ("single", "full") else "single"

    def _pump_ok(self) -> bool:
        """Keep draining? A user-chosen full mode stops when switched to
        single; a fallback stops once single mode could serve again (the
        ambiguous widget is gone), checked every 10 s."""
        if self._pump_for == "full":
            return self._mode() == "full"
        if self._mode() == "full":
            return True
        now = time.time()
        if now - self._pump_check_ts < 10.0:
            return True
        self._pump_check_ts = now
        return self._by_name_idx is None or self._single_targets() is None

    def _single_targets(self):
        """[(oid, name)] to ask for, or None when single mode cannot
        serve them (a wanted name is not unique) and full mode must."""
        try:
            wanted = set(self._wanted_fn() or ()) if self._wanted_fn else set()
        except Exception:
            wanted = set()
        with self._lock:
            by_path = {path: oid for oid, path in self._paths.items()}
            counts: dict[str, int] = {}
            for f in self._sensors.values():
                n = str(f.get("name") or "")
                counts[n] = counts.get(n, 0) + 1
            out = []
            for path in sorted(wanted):
                oid = by_path.get(path)
                if oid is None:
                    continue        # not on this PC (any more); widget shows a dash
                name = str(self._sensors.get(oid, {}).get("name") or "")
                if not name or counts.get(name, 0) != 1:
                    self._fallback = "sensor name not unique: %s" % name
                    return None
                out.append((oid, name))
        return out

    def _run(self):
        while not self._stop.is_set():
            if self._gate() and self._suspended():
                with self._lock:
                    if self._state == "online":
                        self._state = "paused"
                        print("[signalrgb-sensors] paused: wallpaper is paused, "
                              "disconnected from SignalRGB")
                if self._stop.wait(1.0):
                    return
                continue
            if not self._gate() or time.time() < self._next_attempt_ts:
                if self._stop.wait(1.0):
                    return
                continue
            if not self._session_lock.acquire(blocking=False):
                if self._stop.wait(1.0):
                    return
                continue
            try:
                if self._mode() == "single":
                    self._session_single()
                else:
                    with self._lock:
                        self._effective_mode, self._fallback = "full", ""
                    self._pump_for = "full"
                    self._session(one_shot=False)
            except Exception as e:
                self._fail(e)
            finally:
                self._session_lock.release()

    def _session_single(self):
        # 1. The catalogue (names, paths, units) and the getter's index
        #    come from ONE init per SignalRGB session; that connection is
        #    closed straight away, so it never queues updates.
        if not self._catalog_ok or self._by_name_idx is None:
            self._session(one_shot=True)
            with self._lock:
                self._catalog_ok = self._state == "online"
            if self._state != "online":
                return
        if self._by_name_idx is None:
            with self._lock:
                self._fallback = "SignalRGB has no getValueByName"
                self._effective_mode = "full"
            self._pump_for = "fallback"
            self._session(one_shot=False)
            return
        targets = self._single_targets()
        if targets is None:
            with self._lock:
                self._effective_mode = "full"
            self._pump_for = "fallback"
            self._session(one_shot=False)
            return
        with self._lock:
            self._effective_mode, self._fallback = "single", ""
        if not targets:
            # Nothing of SignalRGB's is on screen (LHM paths only, or a
            # widget without a sensor yet): no connection at all.
            self._resume_from_pause()
            self._stop.wait(self.SINGLE_INTERVAL_S)
            return
        # 2. A connection WITHOUT init. SignalRGB sends such a client no
        #    property updates at all (measured), only the replies.
        sock = socket.create_connection((self.HOST, self._port),
                                        timeout=self.CONNECT_TIMEOUT_S)
        try:
            sock.settimeout(self.READ_TIMEOUT_S)
            self._handshake(sock)
            req = 100
            nulls: dict[str, int] = {}
            got_any = False
            while (not self._stop.is_set() and self._gate()
                   and not self._suspended() and self._mode() == "single"):
                t0 = time.time()
                targets = self._single_targets()
                if targets is None:
                    return          # next round runs full mode
                for oid, name in targets:
                    req += 1
                    self._send_invoke(sock, req, name)
                    raw = self._recv_reply(sock, req)
                    val = self._parse_value(raw)
                    if val is None:
                        nulls[name] = nulls.get(name, 0) + 1
                        if nulls[name] >= 5:
                            # Gone or renamed (SignalRGB restarted, hardware
                            # changed): reload the catalogue.
                            with self._lock:
                                self._catalog_ok = False
                            return
                        continue
                    nulls.pop(name, None)
                    got_any = True
                    with self._lock:
                        f = self._sensors.get(oid)
                        if f is not None:
                            f["value"] = val
                            f["valueStr"] = str(raw)
                if got_any:
                    self._resume_from_pause()
                with self._lock:
                    if self._state == "online":
                        self._last_ok_ts = time.time()
                while time.time() - t0 < self.SINGLE_INTERVAL_S:
                    if self._stop.wait(0.25):
                        return
                    if (not self._gate() or self._suspended()
                            or self._mode() != "single"):
                        return
        finally:
            try:
                sock.close()
            except Exception:
                pass

    def _resume_from_pause(self):
        # v2.7.0-beta.8: leaving a pause in single mode. Full mode re-inits
        # and _load_sensor_refs sets "online"; single mode keeps the
        # catalogue (still valid within a SignalRGB session) and so never
        # passed through there -- the state stuck at "paused" and
        # get_snapshot() kept returning nothing. Reported after a 1-2 h
        # game: "jetzt wo beendet kommen die Widgets nicht wieder".
        with self._lock:
            if self._state != "paused":
                return
            self._state = "online"
            self._last_error = ""
            self._last_ok_ts = time.time()
        print("[signalrgb-sensors] online again after the pause")

    _VALUE_RE = re.compile(r"\s*(-?\d+(?:[.,]\d+)?)")

    @classmethod
    def _parse_value(cls, raw):
        # getValueByName answers with valueStr ("53°C", "0.89V", "38%").
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return float(raw)
        if not isinstance(raw, str):
            return None
        m = cls._VALUE_RE.match(raw)
        return float(m.group(1).replace(",", ".")) if m else None

    def _fail(self, e: Exception):
        if isinstance(e, (ConnectionRefusedError, socket.timeout, TimeoutError)) \
                and not isinstance(e, _WebPipeIncompatible):
            running, version = self._process_info()
            state = "unavailable" if running else "not_running"
            err = "nothing listening on port %d" % self._port
        elif isinstance(e, _WebPipeIncompatible):
            running, version = self._process_info()
            state, err = "incompatible", str(e)
        else:
            # Lost an established session (SignalRGB quit or restarted).
            # Re-probe soon; the next attempt sorts out which state it is.
            running, version = self._process_info()
            state = "not_running" if not running else "unavailable"
            err = "%s: %s" % (type(e).__name__, e)
        with self._lock:
            prev = self._state
            self._state = state
            self._last_error = err
            self._catalog_ok = False
            self._version = version or self._version
            self._next_attempt_ts = time.time() + (
                5.0 if prev == "online" else self.RETRY_INTERVAL_S)
        if prev != state:
            print(f"[signalrgb-sensors] {state}: {err}")

    # ── session ───────────────────────────────────────────────────────
    def _session(self, one_shot: bool):
        with self._lock:
            self._last_attempt_ts = time.time()
        try:
            sock = socket.create_connection((self.HOST, self._port),
                                            timeout=self.CONNECT_TIMEOUT_S)
        except OSError as e:
            # Nothing listening. Whether that means "too old" or "not
            # running" is decided in _fail() from the process list.
            raise ConnectionRefusedError(str(e)) from e
        try:
            sock.settimeout(self.READ_TIMEOUT_S)
            # Past this point something IS listening, so any failure to
            # speak the protocol -- including silence -- is
            # "incompatible", never "too old / not running".
            try:
                self._handshake(sock)
                self._send_json(sock, {"type": 3, "id": 0})
                init = self._recv_json(sock, want_response_id=0)
            except (socket.timeout, TimeoutError) as e:
                raise _WebPipeIncompatible(
                    "no reply to init within %.0f s" % self.READ_TIMEOUT_S) from e
            except ConnectionError as e:
                raise _WebPipeIncompatible("closed during init: %s" % e) from e
            self._load_init(init)
            del init
            running, version = self._process_info()
            with self._lock:
                if version:
                    self._version = version
            if one_shot or self._state != "online":
                if self._state == "monitoring_off":
                    with self._lock:
                        self._next_attempt_ts = time.time() + self.MONITORING_OFF_RETRY_S
                return
            print(f"[signalrgb-sensors] online: {len(self._paths)} sensors"
                  + (f" (SignalRGB {self._version})" if self._version else ""))
            self._pump(sock)
        finally:
            try:
                sock.close()
            except Exception:
                pass

    def _pump(self, sock):
        # Idle goes out immediately after every update, never throttled.
        #
        # The server releases ONE message per idle, not everything that
        # piled up, so holding the idle back starves the sensors behind
        # whatever else changed (lighting, devices): a 1 s throttle in the
        # first version left CPU Load updating once in 15 s instead of at
        # 1 Hz. Draining freely measured 214 KB/s, ~9 messages/s and 0.1 %
        # of one core on an i9-13900K with 68 sensors -- cheap, and only
        # while a sensor widget is placed.
        while (not self._stop.is_set() and self._gate()
               and not self._suspended() and self._pump_ok()):
            self._send_json(sock, {"type": 4})
            # The server answers an idle only when something changed.
            # Wait for readability in short slices so a removed widget
            # or a shutdown is noticed within a second, and only start
            # reading once a frame is actually there -- a timeout in
            # the middle of a frame would desynchronise the stream.
            while not self._stop.is_set():
                r, _, _ = select.select([sock], [], [], 1.0)
                if r:
                    break
                if not self._gate() or self._suspended() or not self._pump_ok():
                    return
            else:
                return
            msg = self._recv_json(sock)
            if msg.get("type") == 2:
                self._apply_update(msg.get("data") or [])
            with self._lock:
                if self._state == "online":
                    self._last_ok_ts = time.time()

    # ── protocol: init + updates ──────────────────────────────────────
    def _load_init(self, msg: dict):
        if not isinstance(msg, dict) or msg.get("type") != 10:
            raise _WebPipeIncompatible("init reply has unexpected shape")
        data = msg.get("data")
        monitor = data.get("monitor") if isinstance(data, dict) else None
        if not isinstance(monitor, dict):
            raise _WebPipeIncompatible("no 'monitor' object (SignalRGB too old?)")
        props = monitor.get("properties")
        if not isinstance(props, list):
            raise _WebPipeIncompatible("'monitor' has no property list")
        mon_idx, sensors_val, disabled = {}, None, False
        for p in props:
            if not (isinstance(p, list) and len(p) >= 4):
                continue
            mon_idx[str(p[0])] = p[1]
            if p[1] == "sensors":
                sensors_val = p[3]
            elif p[1] == "monitoringDisabled":
                disabled = bool(p[3])
        if sensors_val is None:
            raise _WebPipeIncompatible("'monitor' exposes no 'sensors'")
        by_name_idx = None
        for m in monitor.get("methods") or []:
            if isinstance(m, list) and len(m) >= 2 and m[0] == "getValueByName" \
                    and isinstance(m[1], int):
                by_name_idx = m[1]
        with self._lock:
            self._monitor_idx = mon_idx
            self._by_name_idx = by_name_idx
        self._load_sensor_refs(sensors_val if isinstance(sensors_val, list) else [],
                               disabled)

    def _load_sensor_refs(self, refs: list, disabled: bool = False):
        sensors, names = {}, {}
        for ref in refs:
            if not isinstance(ref, dict):
                continue
            oid = ref.get("id")
            props = (ref.get("data") or {}).get("properties")
            if not oid or not isinstance(props, list):
                continue
            fields = {}
            for p in props:
                if isinstance(p, list) and len(p) >= 4:
                    names[str(p[0])] = p[1]
                    if p[1] != "history":
                        fields[p[1]] = p[3]
            sensors[oid] = fields
        if sensors and not any("value" in f and "name" in f for f in sensors.values()):
            raise _WebPipeIncompatible("sensor objects lack name/value")
        with self._lock:
            self._sensors = sensors
            self._prop_names = names or self._prop_names
            self._paths = self._assign_paths(sensors)
            if disabled or not sensors:
                self._state = "monitoring_off"
                self._last_error = "SignalRGB monitoring is switched off"
            else:
                if self._state != "online":
                    self._last_error = ""
                self._state = "online"
                self._last_ok_ts = time.time()

    def _assign_paths(self, sensors: dict) -> dict:
        # `uid` is "group:name" and is not unique (two "CPU Fan"s), and the
        # QObject id is regenerated per SignalRGB session, so neither can
        # be what a saved widget points at. group/name with an ordinal for
        # repeats is stable across restarts as long as the order is.
        seen: dict[str, int] = {}
        out = {}
        for oid, f in sensors.items():
            group = str(f.get("group") or "Other").strip() or "Other"
            name = str(f.get("name") or f.get("uid") or "?").strip() or "?"
            base = f"{self.PREFIX} / {group} / {name}"
            n = seen.get(base, 0) + 1
            seen[base] = n
            out[oid] = base if n == 1 else f"{base} #{n}"
        return out

    def _apply_update(self, entries: list):
        for e in entries:
            if not isinstance(e, dict):
                continue
            oid, props = e.get("object"), e.get("properties")
            if not isinstance(props, dict):
                continue
            if oid == "monitor":
                with self._lock:
                    mon_idx = dict(self._monitor_idx)
                for idx, val in props.items():
                    name = mon_idx.get(str(idx))
                    if name == "sensors" and isinstance(val, list):
                        self._load_sensor_refs(val)
                    elif name == "monitoringDisabled":
                        with self._lock:
                            if val:
                                self._state = "monitoring_off"
                                self._last_error = "SignalRGB monitoring is switched off"
                            elif self._sensors:
                                self._state = "online"
                continue
            with self._lock:
                s = self._sensors.get(oid)
                if s is None:
                    continue
                for idx, val in props.items():
                    name = self._prop_names.get(str(idx))
                    if name and name != "history":
                        s[name] = val

    @classmethod
    def _norm_unit(cls, unit) -> str:
        u = str(unit or "").strip()
        return cls._UNITS.get(u.lower(), u)

    # ── protocol: WebSocket client (RFC 6455, stdlib only) ────────────
    def _handshake(self, sock):
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((
            f"GET / HTTP/1.1\r\nHost: {self.HOST}:{self._port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = sock.recv(1024)
            if not chunk:
                raise _WebPipeIncompatible("connection closed during handshake")
            head += chunk
            if len(head) > 16384:
                raise _WebPipeIncompatible("oversized handshake reply")
        status = head.split(b"\r\n", 1)[0]
        if b" 101" not in status:
            raise _WebPipeIncompatible(
                "no WebSocket upgrade (%s)" % status.decode("latin-1", "replace")[:60])
        expected = base64.b64encode(hashlib.sha1(
            (key + WS_GUID.decode()).encode()).digest())
        if expected not in head:
            raise _WebPipeIncompatible("bad Sec-WebSocket-Accept")

    @staticmethod
    def _recv_exact(sock, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(min(n - len(buf), 1 << 20))
            if not chunk:
                raise ConnectionError("WebPipe closed the connection")
            buf += chunk
        return bytes(buf)

    def _send_invoke(self, sock, req_id: int, name: str):
        """The single exception to init/idle: monitor.getValueByName, a
        read-only getter, at the index the init reply named. Nothing
        else can be invoked through here."""
        if self._by_name_idx is None:
            raise ValueError("getValueByName index unknown")
        self._send_frame(sock, 0x1, json.dumps(
            {"type": 6, "id": int(req_id), "object": "monitor",
             "method": self._by_name_idx, "args": [str(name)]}).encode())

    def _recv_reply(self, sock, req_id: int):
        while True:
            msg = self._recv_json(sock)
            if msg.get("type") == 10 and msg.get("id") == req_id:
                return msg.get("data")

    def _send_frame(self, sock, opcode: int, payload: bytes):
        # Client frames MUST be masked (RFC 6455 5.3).
        mask = os.urandom(4)
        n = len(payload)
        head = bytearray([0x80 | opcode])
        if n < 126:
            head.append(0x80 | n)
        elif n < 65536:
            head.append(0x80 | 126)
            head += struct.pack(">H", n)
        else:
            head.append(0x80 | 127)
            head += struct.pack(">Q", n)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
        sock.sendall(bytes(head) + mask + masked)

    def _send_json(self, sock, obj: dict):
        # The only two messages this class ever sends: init (3) and
        # idle (4). Anything else would be a write into SignalRGB.
        # A real raise, not an assert: asserts vanish under `python -O`.
        if obj.get("type") not in (3, 4):
            raise ValueError("WebPipe access is read-only")
        self._send_frame(sock, 0x1, json.dumps(obj).encode())

    def _recv_message(self, sock) -> bytes:
        parts, total = [], 0
        while True:
            b1, b2 = self._recv_exact(sock, 2)
            fin, opcode = b1 & 0x80, b1 & 0x0F
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._recv_exact(sock, 2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._recv_exact(sock, 8))[0]
            mask = self._recv_exact(sock, 4) if b2 & 0x80 else None
            if total + n > self.MAX_MESSAGE_BYTES:
                raise _WebPipeIncompatible("message exceeds %d bytes"
                                           % self.MAX_MESSAGE_BYTES)
            data = self._recv_exact(sock, n) if n else b""
            if mask:
                data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
            if opcode == 0x8:
                raise ConnectionError("WebPipe sent close")
            if opcode == 0x9:
                self._send_frame(sock, 0xA, data)
                continue
            if opcode == 0xA:
                continue
            parts.append(data)
            total += n
            if fin:
                return b"".join(parts)

    def _recv_json(self, sock, want_response_id=None) -> dict:
        for _ in range(64):
            raw = self._recv_message(sock)
            try:
                msg = json.loads(raw)
            except ValueError:
                raise _WebPipeIncompatible("reply is not JSON")
            if want_response_id is None:
                return msg if isinstance(msg, dict) else {}
            if isinstance(msg, dict) and msg.get("type") == 10 \
                    and msg.get("id") == want_response_id:
                return msg
        raise _WebPipeIncompatible("no init reply")


# v2.7.0-beta.7: the wallpaper page's SENSOR_AUTO_ROLES / _resolveAutoSensor
# (wallpaper/index.html), mirrored so single mode asks SignalRGB for
# exactly the sensor the page will show. test_signalrgb_webpipe.py keeps
# the two in step.
_SENSOR_AUTO_ROLES = {
    "cpu-temp":    (("°C",), (r"^CPU Package( Temp(erature)?)?$", r"Tctl|Tdie",
                              r"^CPU Temp(erature)?$")),
    "gpu-temp":    (("°C",), (r"^GPU Core Temp(erature)?$", r"^GPU Temp(erature)?$",
                              r"^GPU Core$")),
    "gpu-load":    (("%",),  (r"^GPU Load$", r"^GPU Core( Load)?$",
                              r"^GPU (Usage|Utili[sz]ation)$")),
    "liquid-temp": (("°C",), (r"liquid|coolant|water",)),
    "pump":        (("RPM",), (r"pump",)),
}


def _resolve_auto_sensor(role: str, snap: dict) -> str:
    spec = _SENSOR_AUTO_ROLES.get(role)
    if not spec or not snap:
        return ""
    units, prefer = spec
    paths = sorted(snap, key=lambda p: (0 if p.startswith("SignalRGB / ") else
                                        1 if p.startswith("Glimmer / ") else 2, p))
    for pat in prefer:
        rx = re.compile(pat, re.I)
        for p in paths:
            e = snap.get(p)
            if not e or e.get("unit") not in units:
                continue
            if rx.search(p.split(" / ")[-1]):
                return p
    return ""


class SensorSources:
    """LibreHardwareMonitor, SignalRGB and Glimmer behind one interface.

    v2.6.0. Wired in where HwMonPoller used to be (the broadcaster's
    /hwmon/sensors provider and SysStatsPoller's `hwmon` merge), so the
    wallpaper page, the hardware-sensor widget and the Configurator's
    picker see one list and need no second code path. SignalRGB paths
    carry a "SignalRGB / " prefix and Glimmer's "Glimmer / ", so the
    sources cannot collide.

    The legacy status fields keep their LHM meaning -- the picker's
    placeholder text was written against them -- and per-source detail
    is added under `sources`.
    """

    def __init__(self, lhm=None, signalrgb=None, glimmer=None):
        self.lhm = lhm
        self.signalrgb = signalrgb
        self.glimmer = glimmer

    def get_snapshot(self) -> dict:
        out = {}
        if self.lhm is not None:
            out.update(self.lhm.get_snapshot())
        if self.signalrgb is not None:
            out.update(self.signalrgb.get_snapshot())
        if self.glimmer is not None:
            out.update(self.glimmer.get_snapshot())
        return out

    def get_status(self) -> dict:
        lhm = self.lhm.get_status() if self.lhm is not None else \
            {"online": False, "sensorCount": 0, "lastError": "", "lastPayloadBytes": 0}
        sig = self.signalrgb.get_status() if self.signalrgb is not None else \
            {"state": "idle", "online": False, "sensorCount": 0}
        gl = self.glimmer.get_status() if self.glimmer is not None else \
            {"online": False, "sensorCount": 0}
        status = dict(lhm)
        status["online"] = bool(lhm.get("online") or sig.get("online") or gl.get("online"))
        status["sensorCount"] = int(lhm.get("sensorCount") or 0) + \
                                int(sig.get("sensorCount") or 0) + \
                                int(gl.get("sensorCount") or 0)
        status["sources"] = {"lhm": lhm, "signalrgb": sig, "glimmer": gl}
        return status

    def probe_if_stale(self) -> None:
        if self.glimmer is not None:
            self.glimmer.probe_if_stale()
        if self.signalrgb is not None:
            self.signalrgb.probe_if_stale()
