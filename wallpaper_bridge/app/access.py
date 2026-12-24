"""Who may talk to the bridge.

The bridge listens on loopback only, but every web page the user opens can
send requests to loopback too. Three checks, applied before any route runs:

1. Host must name loopback. A foreign name means DNS rebinding: a site whose
   domain was pointed at 127.0.0.1 so the browser treats us as that site.
2. A foreign Origin may not change anything (nor open a WebSocket).
3. `Origin: null` proves nothing. A wallpaper loaded from file:// sends it,
   and so does a sandboxed iframe on any web site. It is accepted only from
   a process that is a wallpaper host, and never for changes over HTTP.

Requests without an Origin (curl, the SignalRGB plugin, scripts) are local
programs, not web pages, and stay allowed.
"""

from __future__ import annotations

import urllib.parse

from .env import WS_PORT, psutil
from .wire import _cors_origin_value

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Programs that render the wallpaper page.
_HOST_EXES = frozenset({
    "wallpaper32.exe", "wallpaper64.exe",
    "webwallpaper32.exe", "webwallpaper64.exe",
    "edgewallpaper32.exe", "edgewallpaper64.exe",
})
# Browser engines embedded in some other program; that one decides.
_ENGINE_EXES = frozenset({"msedgewebview2.exe", "cefsharp.browsersubprocess.exe"})

# What the wallpaper page itself sends. Everything else (settings, presets,
# profiles, system actions) belongs to the Configurator.
PAGE_COMMANDS = frozenset({
    "widget-update", "widget-add", "widget-remove", "widgets-lock", "viewport",
})


def _is_host_exe(name: str) -> bool:
    name = (name or "").lower()
    return name in _HOST_EXES or name.startswith("lively")


def loopback_host(host: bytes | str | None) -> bool:
    if not host:
        return True             # HTTP/1.0 clients; browsers always send it
    if isinstance(host, bytes):
        host = host.decode("latin-1")
    try:
        name = (urllib.parse.urlsplit("//" + host.strip()).hostname or "").lower()
    except ValueError:
        return False
    return name in ("127.0.0.1", "localhost", "::1") or name.endswith(".localhost")


def peer_is_wallpaper_host(peer_port: int) -> bool:
    """True if the program at the other end of the connection is Lively or
    Wallpaper Engine. Blocking, but ~1 ms."""
    if psutil is None or not peer_port:
        return False
    try:
        pid = next((c.pid for c in psutil.net_connections("tcp4")
                    if c.pid and c.laddr and c.laddr.port == peer_port
                    and c.raddr and c.raddr.port == WS_PORT), None)
        if not pid:
            return False
        proc = psutil.Process(pid)
        # Climb only out of an embedded engine. A normal browser that Lively
        # or Wallpaper Engine happened to start must not inherit the trust.
        while proc is not None:
            name = proc.name().lower()
            if _is_host_exe(name):
                return True
            if name not in _ENGINE_EXES:
                return False
            proc = proc.parent()
    except Exception as e:
        print(f"[access] cannot identify the client: {type(e).__name__}: {e}")
    return False


def is_null_origin(headers: dict) -> bool:
    return (headers.get(b"origin") or b"").strip().lower() == b"null"


def refusal(method: str, headers: dict, peer_port: int, websocket: bool,
            is_host=None, target: str = "") -> str:
    """Why this request is refused, or "" to let it through."""
    if not loopback_host(headers.get(b"host")):
        return "unknown host name"
    origin = headers.get(b"origin")
    if not origin:
        return ""
    changes = method in UNSAFE_METHODS
    if is_null_origin(headers):
        if changes:
            return "cross-origin request refused"
        # Plugin widgets run in a sandboxed iframe, also in the browser
        # preview, and load their own static files from here.
        if not websocket and target.startswith("/plugins/"):
            return ""
        if not (is_host or peer_is_wallpaper_host)(peer_port):
            return "null origin from a program that is not a wallpaper host"
        return ""
    if (changes or websocket) and not _cors_origin_value(origin):
        return "cross-origin request refused"
    return ""
