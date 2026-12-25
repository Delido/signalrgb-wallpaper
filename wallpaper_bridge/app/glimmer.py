"""Glimmer, a local RGB app that sends the same frames as the SignalRGB
plugin. This module reads its status page: is it running, is it sending to
the wallpaper, and which sensor values does it have.

Read-only, loopback only. The frames themselves arrive over UDP like
SignalRGB's and need no special handling.
"""

from __future__ import annotations

import http.client
import json
import math
import threading

HOST, PORT = "127.0.0.1", 4870
PREFIX = "Glimmer / "


def _text(v, limit: int = 80) -> str:
    return v.strip()[:limit] if isinstance(v, str) else ""


def parse_status(data) -> dict | None:
    """The fields we use, or None if this is not Glimmer's API v1."""
    if not isinstance(data, dict) or data.get("app") != "glimmer" or data.get("api") != 1:
        return None
    wp = data.get("wallpaper")
    sensors = {}
    items = data.get("sensors")
    for s in (items if isinstance(items, list) else [])[:64]:
        if not isinstance(s, dict):
            continue
        name, unit, value = _text(s.get("name")), _text(s.get("unit"), 12), s.get("value")
        if not name or isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            continue
        sensors[PREFIX + name] = {"value": value, "raw": f"{value} {unit}".strip(),
                                  "unit": unit, "source": "glimmer"}
    return {"version": _text(data.get("version"), 24),
            "status": _text(wp.get("status"), 16) if isinstance(wp, dict) else "",
            "sensors": sensors}


class GlimmerPoller:
    ACTIVE_S = 1.0      # a sensor widget is placed
    IDLE_S = 5.0        # only "is it running?"
    ABSENT_S = 10.0     # nothing answers
    TIMEOUT_S = 1.0
    MAX_BYTES = 256 * 1024
    MISSES = 3          # one slow answer is not "gone"

    def __init__(self, should_poll=None, port: int = PORT):
        self._should_poll = should_poll or (lambda: False)
        self._port = port
        self._misses = 0
        # Replaced as a whole, never edited: readers need no lock.
        self._info: dict | None = None
        self._stop = threading.Event()
        self._wake = threading.Event()

    def start(self):
        threading.Thread(target=self._run, name="glimmer", daemon=True).start()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def _run(self):
        while not self._stop.is_set():
            delay = self.poll()
            # At most one question a second, however often we are woken.
            if self._stop.wait(1.0):
                return
            self._wake.wait(max(0.0, delay - 1.0))
            self._wake.clear()

    def is_sending(self) -> bool:
        """For every frame of a screen set to Glimmer, so only a look at
        the last answer. "No" is checked again at once: frames are
        arriving, so Glimmer may have started since."""
        info = self._info
        if info is not None and info["status"] == "on":
            return True
        self._wake.set()
        return False

    def _fetch(self) -> dict | None:
        conn = http.client.HTTPConnection(HOST, self._port, timeout=self.TIMEOUT_S)
        try:
            conn.request("GET", "/api/v1/status")
            r = conn.getresponse()
            body = r.read(self.MAX_BYTES + 1)
            if r.status != 200 or len(body) > self.MAX_BYTES:
                return None
            return parse_status(json.loads(body))
        except (OSError, ValueError, RecursionError, http.client.HTTPException):
            return None
        finally:
            conn.close()

    def poll(self) -> float:
        """Ask once; returns the seconds until the next question."""
        info = self._fetch()
        if info is not None:
            if self._info is None:
                print(f"[glimmer] found, version {info['version'] or '?'}")
            self._info, self._misses = info, 0
            return self.ACTIVE_S if self._should_poll() else self.IDLE_S
        if self._info is None:
            return self.ABSENT_S
        self._misses += 1
        if self._misses < self.MISSES:
            return 1.0
        print("[glimmer] gone")
        self._info, self._misses = None, 0
        return self.ABSENT_S

    def probe_if_stale(self) -> None:
        """The sensor picker was opened: answer from a fresh reading."""
        self.poll()

    def get_snapshot(self) -> dict:
        info = self._info
        return dict(info["sensors"]) if info else {}

    def get_status(self) -> dict:
        info = self._info
        n = len(info["sensors"]) if info else 0
        return {"running": info is not None,
                "version": info["version"] if info else "",
                "status": info["status"] if info else "",
                "online": n > 0, "sensorCount": n}
