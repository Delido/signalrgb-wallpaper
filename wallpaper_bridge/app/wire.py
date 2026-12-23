"""HTTP and WebSocket primitives shared by the server and the pollers."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import mimetypes
import os
import struct
import urllib.parse

from .env import WS_HOST, WS_PORT
from .schema import MAX_SCREEN_INDEX, SERVABLE_EXTS, VIDEO_EXTS


# v1.2.13: lock CORS / WS-Origin to the bridge's own loopback origins.
# Pre-v1.2.13 every endpoint returned `Access-Control-Allow-Origin: *`
# and the WS handshake accepted any Origin. That meant any web page
# the user happened to visit could `fetch("http://127.0.0.1:17320/...")`
# from the background and mutate the wallpaper / settings / library —
# a real one-click-attack surface even though the bridge itself only
# binds to 127.0.0.1. Trust is now per-origin: the Configurator
# served by the bridge (port-bound), the Builder served by the bridge,
# the live-preview iframe (same origin), the Lively / WE WebView2
# `null` origin (file:// pages have an opaque null Origin), and
# explicitly nothing else.
_ALLOWED_HTTP_ORIGINS = frozenset({
    f"http://{WS_HOST}:{WS_PORT}",
    f"http://127.0.0.1:{WS_PORT}",
    f"http://localhost:{WS_PORT}",
    "null",   # file:// + the WebView2 sandbox
})
def _cors_origin_value(origin: bytes | str | None) -> str:
    """Echo back the request's Origin header if it's whitelisted, else
    an empty string (browsers treat that as 'no Allow-Origin', and the
    request is blocked). We deliberately do NOT default to '*' on
    unknown origins.

    The explicit allowlist (_ALLOWED_HTTP_ORIGINS) covers the bridge's
    own loopback URL + `null` for file://-style WebView2 pages. On top
    of that we also accept any host whose name is `127.0.0.1`,
    `localhost`, or a `*.localhost` subdomain — both **Lively** and
    **Wallpaper Engine** serve their WebView2 wallpaper pages from
    a random-hex `<id>.localhost` HTTPS origin
    (e.g. `https://bbeebe4f83f8bc83.localhost`). RFC 6761 reserves
    `.localhost` for loopback, so a remote site can't impersonate
    it — browsers resolve `.localhost` to 127.0.0.1 directly."""
    if not origin:
        return ""
    if isinstance(origin, bytes):
        try: origin = origin.decode("latin-1")
        except Exception: return ""
    origin = origin.strip()
    if origin in _ALLOWED_HTTP_ORIGINS:
        return origin
    try:
        parsed = urllib.parse.urlparse(origin)
        host = (parsed.hostname or "").lower()
        if host == "127.0.0.1" or host == "localhost" or host.endswith(".localhost"):
            return origin
    except Exception:
        pass
    return ""

# Max payload size accepted on POST /screen/<N>/background. Generous (50 MB)
# but bounded — the builder caps output well below this in practice.
MAX_BACKGROUND_UPLOAD_BYTES = 200 * 1024 * 1024  # 200 MB — generous to leave room for video uploads (10-30s 1080p MP4 = 20-80 MB; 4K loops can reach 150 MB)

WS_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


# ============================================================================
# WebSocket helpers
# ============================================================================

def parse_http_headers(raw: bytes) -> dict:
    headers = {}
    for line in raw.split(b"\r\n")[1:]:
        if b":" in line:
            k, _, v = line.partition(b":")
            headers[k.strip().lower()] = v.strip()
    return headers


def _acao(headers=None) -> str:
    """Resolve the Access-Control-Allow-Origin header value for an
    outgoing response. v1.2.13 hardening: the previous `*` default
    let any random web page the user visited probe / mutate the
    bridge in the background. We now only echo back an Origin that
    appears in `_ALLOWED_HTTP_ORIGINS`; the bridge's own loopback
    URL is the safe default when the caller has no headers in hand
    (background pushes, internally-generated responses)."""
    if headers is not None:
        try:
            allowed = _cors_origin_value(headers.get(b"origin"))
            if allowed:
                return allowed
        except Exception:
            pass
    return f"http://{WS_HOST}:{WS_PORT}"


def make_handshake(request: bytes) -> bytes | None:
    headers = parse_http_headers(request)
    if headers.get(b"upgrade", b"").lower() != b"websocket":
        return None
    key = headers.get(b"sec-websocket-key")
    if not key:
        return None
    accept = base64.b64encode(hashlib.sha1(key + WS_GUID).digest()).decode()
    return (
        "HTTP/1.1 101 Switching Protocols\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
    ).encode()


def _encode_frame(opcode: int, payload: bytes) -> bytes:
    header = bytearray([0x80 | (opcode & 0x0f)])  # FIN=1 + opcode
    n = len(payload)
    if n < 126:
        header.append(n)
    elif n < 65536:
        header.append(126)
        header += struct.pack(">H", n)
    else:
        header.append(127)
        header += struct.pack(">Q", n)
    return bytes(header) + payload


def encode_binary_frame(payload: bytes) -> bytes:
    return _encode_frame(0x2, payload)


def encode_text_frame(text: str) -> bytes:
    return _encode_frame(0x1, text.encode("utf-8"))


def encode_ping_frame(payload: bytes = b"") -> bytes:
    """v2.4.1: server→client WS ping (opcode 0x9). Used by the
    keepalive task to detect half-open sockets after a Windows
    sleep/resume — see WsBroadcaster._keepalive_loop()."""
    return _encode_frame(0x9, payload)


# v2.4.1: sentinel returned by read_client_text_frame() when the frame
# was a pong. The read loop treats it as "client is alive" and refreshes
# the last-seen timestamp. Distinct from "" (ignored frame) so an
# ordinary binary/fragmented frame doesn't count as liveness proof.
PONG_SENTINEL = "\x00__pong__"


async def read_client_text_frame(reader) -> str | None:
    """Read one masked client→server WS frame; return its decoded text body
    if it's a text frame, None on close/control/error, PONG_SENTINEL for a
    pong. Skips binary frames silently — the wallpaper page only ever sends
    JSON text messages back to the bridge."""
    try:
        header = await reader.readexactly(2)
    except (asyncio.IncompleteReadError, ConnectionError):
        return None
    b1, b2 = header[0], header[1]
    fin = (b1 & 0x80) != 0
    opcode = b1 & 0x0f
    masked = (b2 & 0x80) != 0
    n = b2 & 0x7f
    if n == 126:
        n = struct.unpack(">H", await reader.readexactly(2))[0]
    elif n == 127:
        n = struct.unpack(">Q", await reader.readexactly(8))[0]
    # v1.2.6: cap the frame size. The wallpaper page only ever sends
    # small single-frame JSON blobs (largest is a Quick-Look apply,
    # a few KB). A header claiming a multi-GB payload — from a bug or
    # a malicious local client — would otherwise make readexactly(n)
    # try to buffer that much and OOM the bridge. 4 MiB is generous
    # headroom (a 4-monitor widgets array can't approach it) and far
    # below anything dangerous.
    MAX_TEXT_FRAME = 4 * 1024 * 1024
    if n > MAX_TEXT_FRAME:
        print(f"[ws] rejecting oversized client frame: {n} bytes")
        return None
    # Browser → server frames MUST be masked per RFC 6455. Reject anything
    # else (defensive — should never happen with real browser clients).
    mask = await reader.readexactly(4) if masked else b"\x00\x00\x00\x00"
    payload = await reader.readexactly(n) if n else b""
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    if opcode == 0x8:    # close
        return None
    if opcode == 0x9:    # ping from the client — RFC 6455 requires a pong
        # v2.4.1: we used to drop these on the floor. Browsers don't
        # normally ping us, but a client that does would otherwise time
        # us out. The caller owns the writer, so signal via sentinel and
        # let it send the pong (readers here have no writer handle).
        return PONG_SENTINEL
    if opcode == 0xA:    # pong — reply to OUR keepalive ping
        return PONG_SENTINEL
    if opcode != 0x1:    # not text → caller skips
        return ""
    if not fin:
        # Wallpaper-page messages are tiny single-frame JSON blobs. Anything
        # fragmented gets dropped rather than reassembled.
        return ""
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError:
        return ""


# ============================================================================
# HTTP image proxy
# ============================================================================

def http_error(writer, code: int, message: str, *, request_headers=None):
    body = message.encode("utf-8")
    status = {400: "Bad Request", 403: "Forbidden", 404: "Not Found",
              415: "Unsupported Media Type", 500: "Server Error"}.get(code, "Error")
    head = (
        f"HTTP/1.1 {code} {status}\r\n"
        f"Content-Type: text/plain; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Access-Control-Allow-Origin: {_acao(request_headers)}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode()
    writer.write(head + body)


async def http_serve_image(writer, query: str, range_hdr: str = "", *, request_headers=None):
    """Serve an image or video file by absolute path.

    v1.2.6 rewrite:
      • Accepts video extensions (was image-only → 415 on video bgs).
      • Honours HTTP Range requests with a 206 Partial Content
        response. Browsers REQUIRE range support to play a <video>
        element from a URL — without it Chromium/CEF often refuse to
        start playback or re-download the whole clip every loop.
      • Streams the file in 256 KiB chunks instead of read_bytes()-ing
        the whole thing into RAM (a 300 MB video bg used to spike the
        bridge's memory by 300 MB per request).
    """
    params = urllib.parse.parse_qs(query)
    raw_path = params.get("path", [""])[0]
    if not raw_path:
        return http_error(writer, 400, "missing 'path' query parameter")
    path = urllib.parse.unquote(raw_path)
    ext = os.path.splitext(path)[1].lower()
    if ext not in SERVABLE_EXTS:
        return http_error(writer, 415, f"unsupported extension: {ext or '(none)'}")
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        return http_error(writer, 404, f"file not found: {abs_path}")
    try:
        size = os.path.getsize(abs_path)
    except OSError as e:
        return http_error(writer, 403, f"cannot stat file: {e}")
    content_type = mimetypes.guess_type(abs_path)[0] or "application/octet-stream"
    is_video = ext in VIDEO_EXTS

    # Parse a single-range "bytes=START-END" header. We don't bother
    # with multi-range (browsers asking a <video> for one range at a
    # time is the only case that matters here).
    start, end = 0, size - 1
    partial = False
    if range_hdr.lower().startswith("bytes="):
        try:
            spec = range_hdr.split("=", 1)[1].split(",", 1)[0].strip()
            lo, _, hi = spec.partition("-")
            if lo == "":
                # suffix range: bytes=-N → last N bytes
                n = int(hi)
                start = max(0, size - n)
                end = size - 1
            else:
                start = int(lo)
                end = int(hi) if hi else size - 1
            end = min(end, size - 1)
            if start > end or start >= size:
                # Unsatisfiable — RFC says 416 with Content-Range */size.
                head = (
                    f"HTTP/1.1 416 Range Not Satisfiable\r\n"
                    f"Content-Range: bytes */{size}\r\n"
                    f"Access-Control-Allow-Origin: {_acao(request_headers)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode()
                writer.write(head)
                return
            partial = True
        except (ValueError, IndexError):
            start, end = 0, size - 1
            partial = False

    length = end - start + 1
    # Image cache is short (background swaps want freshness); video is
    # immutable-ish per timestamped filename so it can cache longer.
    cache = "public, max-age=86400" if is_video else "max-age=10"
    status = "206 Partial Content" if partial else "200 OK"
    head_lines = [
        f"HTTP/1.1 {status}",
        f"Content-Type: {content_type}",
        f"Content-Length: {length}",
        "Accept-Ranges: bytes",
        f"Cache-Control: {cache}",
        f"Access-Control-Allow-Origin: {_acao(request_headers)}",
        "Connection: close",
    ]
    if partial:
        head_lines.insert(3, f"Content-Range: bytes {start}-{end}/{size}")
    writer.write(("\r\n".join(head_lines) + "\r\n\r\n").encode())

    # Stream the requested byte window in chunks with backpressure so a
    # large video doesn't balloon the bridge's memory.
    CHUNK = 256 * 1024
    try:
        with open(abs_path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                buf = f.read(min(CHUNK, remaining))
                if not buf:
                    break
                writer.write(buf)
                remaining -= len(buf)
                try:
                    await writer.drain()
                except Exception:
                    break
    except OSError as e:
        # Headers already sent; best we can do is stop writing.
        print(f"[image] read failed mid-stream: {e}")


def parse_query_screen(target: str) -> int:
    if "?" not in target:
        return 0
    _, _, query = target.partition("?")
    params = urllib.parse.parse_qs(query)
    try:
        n = int(params.get("screen", ["0"])[0])
    except (TypeError, ValueError):
        return 0
    if n < 0 or n > MAX_SCREEN_INDEX:
        return 0
    return n


def parse_query_role(target: str) -> str:
    """Identify what kind of client opened this WS — `wallpaper` (the
    page Lively/WE renders, default for legacy clients) or
    `configurator` (the in-browser settings UI). The Status dialog
    counts only `wallpaper` clients so the user sees actual rendered
    pages, not their own open Configurator tab.

    v2.7.0-beta.5: `preview` is the Configurator's live-preview iframe.
    It gets frames like a wallpaper page but is not one: counting it
    showed "3 / 2" pages with the preview open."""
    if "?" not in target:
        return "wallpaper"
    _, _, query = target.partition("?")
    params = urllib.parse.parse_qs(query)
    role = (params.get("role", ["wallpaper"])[0] or "wallpaper").lower()
    return role if role in ("wallpaper", "configurator", "preview") else "wallpaper"
