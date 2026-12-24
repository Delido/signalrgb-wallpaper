"""Cross-site access to the loopback bridge (app/access.py).

A web page can reach 127.0.0.1 from the user's browser. Reported for
POST /restore; the same gap covered every other changing route, and
`Origin: null` (any sandboxed iframe) opened the WebSocket as well.
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import Results, emit, load_bridge, make_broadcaster  # noqa: E402

b = load_bridge()
from app import access as A  # noqa: E402
from app import broadcaster as BC  # noqa: E402

R = Results("access")
OWN = f"http://127.0.0.1:{b.WS_PORT}"
yes, no = (lambda port: True), (lambda port: False)


def why(method="GET", origin=None, host="127.0.0.1:17320", ws=False, is_host=no, target="/"):
    h = {b"host": host.encode()} if host else {}
    if origin:
        h[b"origin"] = origin.encode()
    return A.refusal(method, h, 50000, ws, is_host, target)


emit("\nchanging requests")
for m in ("POST", "PUT", "PATCH", "DELETE"):
    R.check(f"{m} from a web site is refused", bool(why(m, "https://evil.example")))
    R.check(f"{m} with a null origin is refused, even from a wallpaper host",
            bool(why(m, "null", is_host=yes)))
R.check("the Configurator may", not why("POST", OWN))
R.check("a local program without an Origin may", not why("POST"))
R.check("look-alike host names are foreign",
        all(why("POST", o) for o in ("http://127.0.0.1.evil.example", "http://localhost.evil.example",
                                     "http://evil-localhost", "https://evil.example/127.0.0.1")))

emit("\nDNS rebinding")
for h in ("evil.example", "evil.example:17320", "127.0.0.1.evil.example", "localhost.evil.example"):
    R.check(f"Host {h} is refused", bool(why("GET", host=h)))
for h in ("127.0.0.1:17320", "localhost:17320", "localhost", "abc.localhost:17320", None):
    R.check(f"Host {h} is fine", not why("GET", host=h))

emit("\nnull origin and WebSocket")
R.check("null from a browser is refused", bool(why("GET", "null")) and bool(why("GET", "null", ws=True)))
R.check("null from a wallpaper host is fine",
        not why("GET", "null", is_host=yes) and not why("GET", "null", ws=True, is_host=yes))
R.check("a sandboxed plugin may load its own files, nothing more",
        not why("GET", "null", target="/plugins/x/a.js")
        and bool(why("GET", "null", ws=True, target="/plugins/x/a.js"))
        and bool(why("POST", "null", target="/plugins/x/a.js")))
R.check("a web site gets no WebSocket", bool(why("GET", "https://evil.example", ws=True)))
R.check("the hosts' *.localhost pages do", not why("GET", "https://bbeebe4f83f8bc83.localhost", ws=True))

emit("\nwhich program is a wallpaper host")


class Proc:
    def __init__(self, *chain): self.chain = chain
    def name(self): return self.chain[0]
    def parent(self): return Proc(*self.chain[1:]) if len(self.chain) > 1 else None


class Addr:
    def __init__(self, port): self.port = port


class Conn:
    pid, laddr, raddr = 7, Addr(50000), Addr(A.WS_PORT)


class FakePsutil:
    chain = ()
    net_connections = staticmethod(lambda kind: [Conn])
    Process = staticmethod(lambda pid: Proc(*FakePsutil.chain))


real, A.psutil = A.psutil, FakePsutil
for chain, want in [
    (("webwallpaper64.exe", "webwallpaper64.exe", "wallpaper64.exe"), True),
    (("msedgewebview2.exe", "msedgewebview2.exe", "edgewallpaper64.exe"), True),
    (("msedgewebview2.exe", "Lively.Player.WebView2.exe"), True),
    (("CefSharp.BrowserSubprocess.exe", "Lively.PlayerCefSharp.exe"), True),
    (("msedge.exe", "explorer.exe"), False),
    (("chrome.exe", "Lively.exe"), False),
    (("msedge.exe", "wallpaper64.exe"), False),
    (("msedgewebview2.exe", "ms-teams.exe"), False),
]:
    FakePsutil.chain = chain
    R.eq(" <- ".join(chain), A.peer_is_wallpaper_host(50000), want)
R.eq("an unknown port is not a host", A.peer_is_wallpaper_host(50001), False)
A.psutil = None
R.eq("without psutil: refused, not trusted", A.peer_is_wallpaper_host(50000), False)
A.psutil = real

emit("\nthrough the real dispatcher")


class W:
    def __init__(self): self.d = bytearray(); self.closed = False
    def write(self, x): self.d += x
    async def drain(self): pass
    def close(self): self.closed = True
    def is_closing(self): return self.closed
    def get_extra_info(self, n): return ("127.0.0.1", 50000)


class Rd:
    def __init__(self, head, body=b""): self.h, self.b = head, body
    async def readuntil(self, sep): return self.h
    async def readexactly(self, n):
        x, self.b = self.b[:n], self.b[n:]
        if len(x) < n:
            raise asyncio.IncompleteReadError(x, n)
        return x


restored = []


def call(method, target, *hdrs, body=b"", is_host=False):
    loop = asyncio.new_event_loop()
    real_fn, A.peer_is_wallpaper_host = A.peer_is_wallpaper_host, lambda p: is_host
    try:
        bc = make_broadcaster(b, loop, get_bridge_state=lambda: {"apiToken": "SECRET"})
        bc.bridge_runtime = type("RT", (), {
            "restore_backup_zip": lambda s, d: restored.append(d) or {},
            "build_backup_zip": lambda s: b"PK"})()
        got = []
        bc.handle_client_message = lambda s, m: got.append(m.get("type"))
        w = W()
        head = "\r\n".join([f"{method} {target} HTTP/1.1", *hdrs, f"Content-Length: {len(body)}"]) + "\r\n\r\n"
        loop.run_until_complete(bc.handle_client(Rd(head.encode(), body), w))
        return bytes(w.d).decode("latin-1"), got
    finally:
        A.peer_is_wallpaper_host = real_fn
        loop.close()


H = "Host: 127.0.0.1:17320"
for o in ("https://evil.example", "null"):
    R.check(f"POST /restore, Origin {o} -> 403",
            " 403 " in call("POST", "/restore", H, "Origin: " + o, body=b"zip")[0][:20])
R.eq("...and nothing was restored", restored, [])
R.check("the Configurator can still restore",
        " 200 " in call("POST", "/restore", H, "Origin: " + OWN, body=b"zip")[0][:20] and restored == [b"zip"])
R.check("GET /backup under a foreign host name -> 403",
        " 403 " in call("GET", "/backup", "Host: evil.example:17320")[0][:20])
R.check("GET /config with a null origin from a browser -> 403",
        " 403 " in call("GET", "/config", H, "Origin: null")[0][:20])

from harness import mask_client_frame  # noqa: E402

UP = ("Upgrade: websocket", "Connection: Upgrade", "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==")
CMDS = b"".join(mask_client_frame(0x1, json.dumps({"type": t}).encode())
                for t in ("viewport", "system-action", "bridge-setting-update", "widget-update"))
for role in ("", "&role=configurator"):
    out, got = call("GET", "/?screen=0" + role, H, "Origin: null", *UP, body=CMDS)
    R.check(f"null WebSocket from a browser{role} -> 403", " 403 " in out[:20] and "SECRET" not in out)
    out, got = call("GET", "/?screen=0" + role, H, "Origin: null", *UP, body=CMDS, is_host=True)
    R.check(f"null WebSocket from a wallpaper host{role}: connected, without the token",
            " 101 " in out[:20] and "SECRET" not in out, out[:60])
    R.eq("...and only page commands get through", got, ["viewport", "widget-update"])
out, got = call("GET", "/?screen=0&role=configurator", H, "Origin: " + OWN, *UP, body=CMDS)
R.check("the Configurator gets the token and all commands", "SECRET" in out and len(got) == 4, str(got))

emit("")
sys.exit(0 if R.summary() else 1)
