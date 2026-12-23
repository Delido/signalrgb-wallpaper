"""Every HTTP endpoint, as a mixin of Broadcaster."""

from __future__ import annotations

import asyncio
import copy
import json
import mimetypes
import os
import re
import time
import urllib.parse
import urllib.request
from PIL import Image

from .config import config_path
from .env import BRIDGE_DIR, WS_HOST, WS_PORT, _resource_path
from .i18n import current_lang
from .library import (
    _LIBRARY_SAFE_CHARS,
    _library_apply_order,
    _library_rebuild_catalogue,
    _library_slug,
    _library_update_item,
    _packs_fetch_manifest,
    _packs_install,
    _packs_installed_state,
    _packs_uninstall,
    library_dir,
)
from .schema import N_SCREENS, PRESET_SLOTS, SENSOR_SKINS
from .version import APP_VERSION, WALLPAPER_VERSION
from .wire import MAX_BACKGROUND_UPLOAD_BYTES, _acao, http_error, http_serve_image


FEED_MAX_BYTES = 3 * 1024 * 1024


def _fetch_feed(url: str) -> bytes:
    """Blocking download of one feed; runs in an executor thread."""
    req = urllib.request.Request(url, headers={
        "User-Agent": "SignalRGBWallpaper-Feed",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = resp.read(FEED_MAX_BYTES + 1)
        if len(data) > FEED_MAX_BYTES:
            raise ValueError("feed too large")
        charset = resp.headers.get_content_charset()
    if charset and charset.lower() not in ("utf-8", "utf8"):
        data = data.decode(charset, "replace").encode("utf-8")
    return data


class HttpRoutes:
    """HTTP endpoints. Mixed into Broadcaster, whose state they use."""


    async def _route_image(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        if method == "GET" and target.startswith("/image"):
            query = target.split("?", 1)[1] if "?" in target else ""
            range_hdr = headers.get(b"range", b"").decode("latin-1")
            try:
                await http_serve_image(writer, query, range_hdr, request_headers=headers)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_feed(self, method, target, headers, reader, writer):
        """GET /feed?url=… — download an RSS / Atom feed for the RSS widget.

        Most feeds send no CORS header, so the page cannot read them
        itself. Only URLs that an RSS widget is configured with are
        fetched: anything else would make the bridge an open proxy into
        the local network. Served as plain text so a feed cannot run as a
        document on the bridge's origin."""
        path, _, query = target.partition("?")
        if method != "GET" or path != "/feed":
            return
        url = (urllib.parse.parse_qs(query).get("url") or [""])[0].strip()
        allowed = {
            str((w.get("options") or {}).get("feedUrl") or "").strip()
            for n in range(N_SCREENS)
            for w in ((self.get_settings(n) or {}).get("widgets") or [])
            if isinstance(w, dict) and w.get("type") == "rss"
        }
        if not url.lower().startswith(("http://", "https://")) or url not in allowed:
            http_error(writer, 403, "not a configured feed", request_headers=headers)
        else:
            try:
                body = await asyncio.get_running_loop().run_in_executor(
                    None, _fetch_feed, url)
                writer.write((
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: text/plain; charset=utf-8\r\n"
                    "X-Content-Type-Options: nosniff\r\n"
                    f"Content-Length: {len(body)}\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n").encode() + body)
            except Exception as e:
                print(f"[feed] {type(e).__name__}: {e}")
                http_error(writer, 502, f"feed not reachable: {e}",
                           request_headers=headers)
        try: await writer.drain()
        except Exception: pass
        try: writer.close()
        except Exception: pass

    async def _route_config(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # The SignalRGB plugin XHRs here on every Update() tick to learn how
        # many controllers to announce. Plugin sandbox has no service-level
        # settings UI, so the bridge owns this knob — change it via tray.
        # Match `/config` exactly (with optional query string) — `startswith`
        # would otherwise eat `/configurator` and silently serve JSON in its
        # place.
        if method == "GET" and target.split("?", 1)[0] in ("/config", "/config/"):
            try:
                # The plugin uses screenCount to decide how many virtual
                # controllers to announce. The per-screen viewport[] sidecar
                # lets the plugin auto-derive a matching grid aspect ratio
                # — e.g. 3840×1080 ultrawide gets cols≈3.56×rows instead of
                # a square — so the SignalRGB device's effect samples scale
                # to the actual monitor instead of always being square.
                count = int(self.get_screen_count())
                screens = []
                for i in range(count):
                    try:
                        s = self.get_settings(i)
                        m = s.get("mirrorOf")
                        # v1.2.10: pass through monitorSetup so the Builder
                        # can pick it up via its /config poll (Builder has
                        # no persistent WS so the settings push doesn't
                        # reach it). Without this, Configurator-side span
                        # changes were silently ignored by the Builder.
                        ms = s.get("monitorSetup")
                        if not isinstance(ms, dict):
                            ms = {"mode": "single", "orientations": ["landscape"]}
                        # v1.2.12: per-screen measured plugin send rate.
                        # 0.0 until the UdpReceiver's first 1 s window
                        # closes (i.e. plugin not running yet, or just
                        # started). Configurator displays this next to
                        # the frameRate cap dropdown as orientation.
                        try:
                            mfps = float(self.udp_provider.get_measured_fps(i)) \
                                if self.udp_provider else 0.0
                        except Exception:
                            mfps = 0.0
                        screens.append({
                            "viewportW": int(s.get("viewportW") or 0),
                            "viewportH": int(s.get("viewportH") or 0),
                            # bgImage is included so the Configurator's
                            # Overview card can paint mini-thumbnails for
                            # every screen without opening a WS per tab.
                            "bgImage":   str(s.get("bgImage") or ""),
                            # mirrorOf surfaces in the overview as a small
                            # indicator on mirroring tiles.
                            "mirrorOf":  (int(m) if isinstance(m, int) else None),
                            "monitorSetup": ms,
                            "measuredPluginFps": round(mfps, 1),
                        })
                    except Exception:
                        screens.append({"viewportW": 0, "viewportH": 0,
                                        "bgImage": "", "mirrorOf": None,
                                        "monitorSetup": {"mode": "single",
                                                         "orientations": ["landscape"]},
                                        "measuredPluginFps": 0.0})
                payload = json.dumps({
                    "screenCount": count,
                    "screens": screens,
                    "language": current_lang(),
                }).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_screen_background(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /screen/<N>/background — receive a PNG from the builder
        # and apply it as that screen's background. Body is the raw PNG
        # bytes (no multipart wrapper; Content-Type: image/png). We
        # save with a millisecond-timestamped filename so the wallpaper
        # page re-fetches a fresh URL (avoids stale-image cache hits).
        if method == "POST" and target.startswith("/screen/"):
            parts = target.split("?", 1)[0].strip("/").split("/")
            # ["screen", "<N>", "background"]
            if len(parts) >= 3 and parts[0] == "screen" and parts[2] == "background":
                try:
                    screen_idx = int(parts[1])
                except ValueError:
                    screen_idx = -1
                if 0 <= screen_idx < N_SCREENS:
                    try:
                        content_length = int(headers.get(b"content-length", b"0") or 0)
                    except ValueError:
                        content_length = 0
                    if 0 < content_length <= MAX_BACKGROUND_UPLOAD_BYTES:
                        try:
                            body = await reader.readexactly(content_length)
                            # v1.2.13: magic-byte sniff so an arbitrary
                            # binary payload pretending to be a PNG via
                            # Content-Type can't land in the screens/
                            # folder. PNG + JPEG + WebP + GIF + the
                            # ISO-BMFF video containers the wallpaper
                            # page can play back.
                            valid = (
                                body[:8] == b"\x89PNG\r\n\x1a\n" or
                                body[:3] == b"\xff\xd8\xff" or
                                (body[:4] == b"RIFF" and body[8:12] == b"WEBP") or
                                body[:6] in (b"GIF87a", b"GIF89a") or
                                body[:4] == b"\x1aE\xdf\xa3" or
                                (len(body) > 12 and body[4:8] == b"ftyp")
                            )
                            if not valid:
                                http_error(writer, 400,
                                    "background payload not recognised (PNG / JPEG / WebP / GIF / MP4 / WebM / MOV expected)")
                                try: await writer.drain()
                                except Exception: pass
                                try: writer.close()
                                except Exception: pass
                                return
                            ok = self.update_background(screen_idx, body)
                            if ok:
                                await self.push_settings(screen_idx, self.get_settings(screen_idx))
                                payload = b'{"ok":true}'
                            else:
                                payload = b'{"ok":false}'
                            head = (
                                "HTTP/1.1 200 OK\r\n"
                                "Content-Type: application/json\r\n"
                                f"Content-Length: {len(payload)}\r\n"
                                "Cache-Control: no-store\r\n"
                                "Connection: close\r\n\r\n"
                            ).encode()
                            writer.write(head + payload)
                        except asyncio.IncompleteReadError:
                            http_error(writer, 400, "incomplete body")
                        except Exception as e:
                            http_error(writer, 500, f"upload failed: {e}")
                    else:
                        http_error(writer, 400, f"bad content-length: {content_length} (max {MAX_BACKGROUND_UPLOAD_BYTES})")
                else:
                    http_error(writer, 404, f"unknown screen index: {screen_idx} (allowed 0..{N_SCREENS-1})")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return

    async def _route_screen_settings(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /screen/<N>/settings — body is JSON {key1: val1, key2: val2}
        # for a batch setting update on screen N. Used by the Configurator's
        # "Apply to all screens" buttons: the open WS is bound to one
        # screen, so cross-screen updates need an out-of-band channel.
        # Each key is filtered through the same SETTABLE_SCREEN_KEYS
        # whitelist `setting-update` uses, so the HTTP path can't grow
        # the attack surface past what the WS already exposes.
        if method == "POST" and target.startswith("/screen/"):
            parts2 = target.split("?", 1)[0].strip("/").split("/")
            if len(parts2) >= 3 and parts2[0] == "screen" and parts2[2] == "settings":
                try:
                    screen_idx = int(parts2[1])
                except ValueError:
                    screen_idx = -1
                if 0 <= screen_idx < N_SCREENS:
                    try:
                        content_length = int(headers.get(b"content-length", b"0") or 0)
                    except ValueError:
                        content_length = 0
                    if not (0 < content_length <= 65536):
                        http_error(writer, 400, f"bad content-length: {content_length}")
                        try: await writer.drain()
                        except Exception: pass
                        try: writer.close()
                        except Exception: pass
                        return
                    try:
                        body = await reader.readexactly(content_length)
                        req = json.loads(body.decode("utf-8"))
                        if not isinstance(req, dict):
                            raise ValueError("body must be a JSON object")
                        # update_screen_setting lives on BridgeRuntime, not
                        # here. This called self.update_screen_setting and
                        # therefore raised AttributeError on every request —
                        # the route has never worked. It predates the v2.4.4
                        # route split (verified against the v2.4.4-beta.4
                        # tag) and stayed hidden because the Configurator's
                        # "apply to all screens" buttons are the only
                        # caller, and a failure there looks like the click
                        # not registering.
                        runtime = getattr(self, "bridge_runtime", None)
                        if runtime is None:
                            http_error(writer, 503, "bridge runtime not wired",
                                       request_headers=headers)
                            try: await writer.drain()
                            except Exception: pass
                            try: writer.close()
                            except Exception: pass
                            return
                        applied = 0
                        for key, value in req.items():
                            # Widgets need fresh ids, so they are not a
                            # plain setting.
                            if key == "widgets":
                                snap = runtime.replace_widgets(screen_idx, value)
                            else:
                                snap = runtime.update_screen_setting(screen_idx, str(key), value)
                            if snap is not None:
                                applied += 1
                        payload = json.dumps({"ok": True, "applied": applied}).encode("utf-8")
                        head = (
                            "HTTP/1.1 200 OK\r\n"
                            "Content-Type: application/json\r\n"
                            f"Content-Length: {len(payload)}\r\n"
                            "Cache-Control: no-store\r\n"
                            "Connection: close\r\n\r\n"
                        ).encode()
                        writer.write(head + payload)
                    except asyncio.IncompleteReadError:
                        http_error(writer, 400, "incomplete body")
                    except Exception as e:
                        http_error(writer, 500, f"settings update failed: {e}")
                else:
                    http_error(writer, 404, f"unknown screen index: {screen_idx}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return

    async def _route_builder(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # Local in-browser wallpaper builder. Opened via the tray "Build
        # Wallpaper…" menu item. Pure client-side canvas app — we just
        # serve the static HTML file bundled alongside the exe.
        if method == "GET" and target.split("?", 1)[0] in ("/builder", "/builder/"):
            try:
                builder_path = _resource_path("builder.html")
                data = builder_path.read_bytes()
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: text/html; charset=utf-8\r\n"
                    f"Content-Length: {len(data)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + data)
            except FileNotFoundError:
                http_error(writer, 500, "builder.html not bundled with this build")
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_widgets_skins(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # Wallpaper library: list + individual file. Files live under
        # %LOCALAPPDATA%\SignalRGBWallpaper\library\ — the installer drops
        # the generated starter set there on install, and the user can
        # also add their own PNGs by hand. `library.json` carries
        # metadata (label, thumb path, etc.); the listing endpoint just
        # streams that file. Individual /library/<name> serves the PNG /
        # thumb bytes back; the Configurator builds img URLs off this
        # path. Path traversal is blocked by rejecting any name with a
        # path separator or dot-dot.
        # v2.3.4-beta: GET /widgets/skins[?type=<type>] — surfaces the
        # bundled skin catalog so the Configurator's widget-config
        # modal can offer a "Skin" picker without duplicating the
        # list. Catalog is hardcoded server-side and mirrored from
        # wallpaper/index.html's SKIN_CATALOG_MIRROR; keep both in
        # sync when adding a new skin (a future iteration can move
        # to dynamic discovery via the wallpaper page on WS open).
        if method == "GET" and target.split("?", 1)[0] == "/widgets/skins":
            qs = target.split("?", 1)[1] if "?" in target else ""
            params = dict(p.split("=", 1) for p in qs.split("&") if "=" in p)
            want = urllib.parse.unquote(params.get("type", ""))
            catalog = {
                "weather": [
                    {"id": "default", "label": "Default"},
                    {"id": "compact", "label": "Compact"},
                    {"id": "hexagon", "label": "Hexagon"},
                ],
                # v2.6.0: shared sensor skins.
                "cpu-meter":       SENSOR_SKINS,
                "ram-meter":       SENSOR_SKINS,
                "hardware-sensor": SENSOR_SKINS,
            }
            if want:
                resp_obj = {"type": want, "skins": catalog.get(want, [])}
            else:
                resp_obj = {"catalog": catalog}
            try:
                payload = json.dumps(resp_obj).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_hwmon_sensors(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # /hwmon/sensors — flat list of every sensor LibreHardwareMonitor
        # is reporting, plus a small status block. The Configurator's
        # hardware-sensor widget options modal calls this to populate
        # the sensor-path dropdown. Returns an empty list when LHM
        # isn't running (status.online = false).
        if method == "GET" and target.split("?", 1)[0] == "/hwmon/sensors":
            try:
                hw = getattr(self, "hwmon_provider", None)
                # v2.6.0: the SignalRGB source only connects while a
                # sensor widget is placed, so someone opening the picker
                # to place their FIRST one would see nothing. Probe once
                # here -- in an executor, because it reads a ~9 MB reply
                # and this coroutine shares the loop with every page.
                probe = getattr(hw, "probe_if_stale", None) if hw else None
                if probe is not None:
                    try:
                        await asyncio.wait_for(
                            asyncio.get_running_loop().run_in_executor(None, probe),
                            timeout=8.0)
                    except Exception:
                        pass
                snap = hw.get_snapshot() if hw else {}
                status = hw.get_status() if hw else {"online": False, "sensorCount": 0}
                items = [
                    {"path": p, "value": entry.get("value"),
                     "unit": entry.get("unit"), "raw": entry.get("raw"),
                     "min": entry.get("min"), "max": entry.get("max"),
                     "source": entry.get("source", "lhm")}
                    for p, entry in sorted(snap.items())
                ]
                payload = json.dumps({"status": status, "items": items}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_health(self, method, target, headers, reader, writer):
        """GET /health — is this install actually working end to end?

        v2.4.11. get_health_status() has existed since v0.8.9 but was
        reachable only through the tray's System-status dialog, which a
        first-time user has no reason to open. Meanwhile the
        Configurator's "connected" pill reports the Configurator's own
        socket to the bridge, which reads to a novice as "everything is
        fine" while the SignalRGB half of the chain can be entirely
        dead.

        Same snapshot, now over HTTP so the Configurator can show it
        where people actually look.
        """
        if method == "GET" and target.split("?", 1)[0] == "/health":
            try:
                runtime = getattr(self, "bridge_runtime", None)
                if runtime is None:
                    snap = {"available": False, "reason": "bridge runtime not wired"}
                else:
                    snap = runtime.get_health_status()
                    snap["available"] = True
                payload = json.dumps(snap).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}",
                           request_headers=headers)
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_openrgb_status(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v1.4.0-beta: status snapshot for the OpenRGB output channel.
        # Configurator polls this every few seconds while its OpenRGB
        # card is visible to render the connection state + device list
        # without taking a WS round-trip per refresh.
        if method == "GET" and target.split("?", 1)[0] == "/openrgb/status":
            try:
                provider = getattr(self, "openrgb_provider", None)
                if provider is None:
                    snap = {
                        "available": False,
                        "enabled":   False,
                        "connected": False,
                        "lastError": "manager not wired",
                        "devices":   [],
                    }
                else:
                    snap = provider.get_status()
                payload = json.dumps(snap).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}",
                           request_headers=headers)
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_channel_status(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v1.5.0-beta: status endpoints for the three new channels.
        # Same single-shot polling pattern as /openrgb/status — Configurator
        # tickles them every 2 s while their sub-panel is visible.
        _v15_status_routes = {
            "/openrgb-input/status":  "openrgb_input_provider",
            # v1.6.2-beta: SDK-server status. Same poll pattern.
            "/openrgb-sdk/status":    "openrgb_sdk_provider",
            "/sacn/status":           "sacn_output_provider",
            "/sacn-input/status":     "sacn_input_provider",
            "/sources/status":        "source_provider",
            "/mqtt/status":           "mqtt_provider",
            "/plugins":               "plugin_provider",
        }
        if method == "GET" and target.split("?", 1)[0] in _v15_status_routes:
            attr = _v15_status_routes[target.split("?", 1)[0]]
            try:
                provider = getattr(self, attr, None)
                snap = (provider.get_status() if provider
                        else {"available": False, "lastError": "manager not wired"})
                payload = json.dumps(snap).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}",
                           request_headers=headers)
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_list(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v2.0.1: /library/packs/* HTTP endpoints removed (see
        # the note above library_dir() for why).

        if method == "GET" and target.split("?", 1)[0] == "/library/list":
            try:
                lib_dir = library_dir()
                cat_path = lib_dir / "library.json"
                if cat_path.exists():
                    payload = cat_path.read_bytes()
                else:
                    payload = b'{"version":1,"items":[]}'
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_file(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""
        if method == "GET" and target.split("?", 1)[0].startswith("/library/"):
            # v1.2.13: defence in depth. The pre-v1.2.13 check rejected
            # literal `/ \ ..` but missed the URL-encoded equivalents
            # (`%2F` `%5C` `%2E%2E`). Path.resolve() below already
            # contains the escape because we re-anchor against
            # library_dir() and refuse anything outside, but failing
            # the request before any filesystem access reduces noise
            # and is a less attractive target. Unquote first, then
            # apply the original literal check, then anchor.
            raw = target.split("?", 1)[0][len("/library/"):]
            try:
                name = urllib.parse.unquote(raw)
            except Exception:
                name = raw
            if (not name
                    or "/" in name or "\\" in name or ".." in name
                    or name.startswith(".")):
                http_error(writer, 400, "bad library filename",
                           request_headers=headers)
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                # Anchor under library_dir() and reject anything whose
                # resolved path escapes it (symlink shenanigans).
                lib = library_dir().resolve()
                fp = (lib / name).resolve()
                try:
                    fp.relative_to(lib)
                except ValueError:
                    http_error(writer, 400, "library path escapes root",
                               request_headers=headers)
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                fp = library_dir() / name
                if not fp.exists() or not fp.is_file():
                    http_error(writer, 404, "library item not found")
                else:
                    # v1.7.5: mtime+size ETag with 304 short-circuit.
                    # Previous 24 h Cache-Control kept stale thumbs in
                    # the CEF cache after a regen of the bundle. Now
                    # the browser revalidates on every request — when
                    # the bytes haven't changed we answer 304 (~70 B,
                    # no body); when they have, the full image flows.
                    st = fp.stat()
                    etag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
                    if_none = headers.get(b"if-none-match", b"").decode(
                        "latin-1", "ignore").strip()
                    if if_none and if_none == etag:
                        head = (
                            "HTTP/1.1 304 Not Modified\r\n"
                            f"ETag: {etag}\r\n"
                            "Cache-Control: no-cache\r\n"
                            f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                            "Connection: close\r\n\r\n"
                        ).encode()
                        writer.write(head)
                    else:
                        body = fp.read_bytes()
                        ct, _ = mimetypes.guess_type(str(fp))
                        if not ct: ct = "application/octet-stream"
                        head = (
                            "HTTP/1.1 200 OK\r\n"
                            f"Content-Type: {ct}\r\n"
                            f"Content-Length: {len(body)}\r\n"
                            f"ETag: {etag}\r\n"
                            "Cache-Control: no-cache\r\n"
                            f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                            "Connection: close\r\n\r\n"
                        ).encode()
                        writer.write(head + body)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_thumb(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /library/thumb — attach a poster thumbnail to an existing
        # library entry. Body is the raw PNG, query string carries
        # ?name=<slug> matching the catalogue id. Saved as <slug>.thumb.png
        # so the existing _library_rebuild_catalogue logic picks it up
        # as the entry's thumb on the next /library/list call. Used by
        # the Configurator to give video-format library items a still-
        # frame poster so the Library tile renders something instead of
        # the broken CSS `background-image: url(*.mp4)` placeholder.
        if method == "POST" and target.split("?", 1)[0] == "/library/thumb":
            qs = target.split("?", 1)[1] if "?" in target else ""
            params = dict(p.split("=", 1) for p in qs.split("&") if "=" in p)
            slug = urllib.parse.unquote(params.get("name", "")).strip()
            # The slug must look like one _library_slug() would have
            # produced — lowercase ascii / digits / `_-`. Anything else
            # is path-traversal-shaped and rejected.
            if (not slug
                    or len(slug) > 96
                    or not all(c in _LIBRARY_SAFE_CHARS for c in slug)):
                http_error(writer, 400, "missing or bad 'name' parameter")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            # Thumbs are tiny — cap at 4 MiB so a buggy client can't
            # tie up the upload path with a giant blob.
            if not (0 < content_length <= 4 * 1024 * 1024):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                if body[:8] != b"\x89PNG\r\n\x1a\n":
                    http_error(writer, 400, "thumb body must be PNG")
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                fp = library_dir() / (slug + ".thumb.png")
                fp.write_bytes(body)
                # v2.2.2: catalogue rebuild moved to executor — was
                # freezing the event loop on large libraries (same
                # pattern as the v2.2.1 autocut / transform fix).
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None, _library_rebuild_catalogue, library_dir())
                payload = json.dumps({"ok": True, "file": fp.name}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 500, f"thumb upload failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_upload(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /library/upload — body is the raw PNG; query string carries
        # ?name=<label>. We slug the label, drop into the user-writable
        # library dir, regenerate library.json so future /library/list
        # calls include the new entry. Bytes capped via the same
        # MAX_BACKGROUND_UPLOAD_BYTES the screen uploader uses.
        if method == "POST" and target.split("?", 1)[0] == "/library/upload":
            qs = target.split("?", 1)[1] if "?" in target else ""
            params = dict(p.split("=", 1) for p in qs.split("&") if "=" in p)
            label = urllib.parse.unquote(params.get("name", "Untitled")).strip() or "Untitled"
            # v1.6.1-beta library categories: the uploader can declare
            # the new entry's category via ?category=template / background
            # / both. Builder uses "template" for raw source uploads,
            # Library tile-add uses "background". Anything unknown
            # falls back to "both" so old clients still get the v1.5
            # behaviour.
            upload_category = params.get("category", "both")
            if upload_category not in ("background", "template", "both"):
                upload_category = "both"
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= MAX_BACKGROUND_UPLOAD_BYTES):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                # Sniff format from the first bytes. PNG / JPEG / WebP
                # / GIF still + animated for images; MP4 / WebM / MOV
                # for video (v1.2-dev). Anything else gets a 400 so
                # we don't silently accept random binaries into the
                # library and have the wallpaper page choke on them.
                ext = None
                if   body[:8] == b"\x89PNG\r\n\x1a\n":     ext = ".png"
                elif body[:3] == b"\xff\xd8\xff":          ext = ".jpg"
                elif body[:4] == b"RIFF" and body[8:12] == b"WEBP":  ext = ".webp"
                elif body[:6] in (b"GIF87a", b"GIF89a"):   ext = ".gif"
                elif body[:4] == b"\x1aE\xdf\xa3":         ext = ".webm"
                # MP4 / MOV use ISO BMFF container — `ftyp` box at
                # offset 4. Subtype byte tells us mp4 vs mov vs m4v
                # but for filing they all play back fine through the
                # <video> element so we just discriminate the two
                # common containers.
                elif len(body) > 12 and body[4:8] == b"ftyp":
                    sub = body[8:12]
                    if   sub == b"qt  ":                   ext = ".mov"
                    elif sub.startswith(b"M4V"):           ext = ".m4v"
                    else:                                  ext = ".mp4"
                if ext is None:
                    http_error(writer, 400, "unsupported file format (need PNG / JPEG / WebP / GIF / MP4 / WebM / MOV)")
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                slug = _library_slug(label, library_dir())
                fp = library_dir() / (slug + ext)
                fp.write_bytes(body)
                # v2.2.0-beta hotfix: optional Luminance-Alpha auto-cut
                # + the catalogue rebuild that follows are CPU-heavy
                # and used to run synchronously inside this async
                # handler — a 4K upload would freeze the whole bridge
                # for ~30-60 s while the event loop blocked. Push both
                # into the default executor so other Configurator /
                # WebSocket / wallpaper requests keep flowing. Also
                # drop WebP method=6 → 4: ~5× faster at near-identical
                # quality for wallpapers.
                want_autocut = (params.get("autocut") == "1"
                        and ext in (".png", ".jpg", ".jpeg", ".bmp", ".webp"))
                def _post_upload_work(initial_fp, do_autocut, slug_name):
                    final_fp = initial_fp
                    if do_autocut:
                        try:
                            im = Image.open(initial_fp).convert("RGB")
                            gray = im.convert("L")
                            # alpha = 255 − lum so bright pixels go
                            # transparent. Linear curve, no thresholds.
                            alpha = gray.point(lambda v: 255 - v)
                            rgba = im.convert("RGBA")
                            rgba.putalpha(alpha)
                            # Always WebP-encode the auto-cut output so the
                            # alpha channel is honoured by the catalogue.
                            initial_fp.unlink(missing_ok=True)
                            final_fp = library_dir() / (slug_name + ".webp")
                            rgba.save(final_fp, format="WebP",
                                      quality=88, method=4)
                        except Exception as e:
                            print(f"[upload-autocut] {slug_name}: {e}")
                    _library_rebuild_catalogue(library_dir())
                    return final_fp
                loop = asyncio.get_event_loop()
                fp = await loop.run_in_executor(
                    None, _post_upload_work, fp, want_autocut, slug)
                # Apply the uploader-specified category to the
                # freshly-catalogued entry. Done AFTER rebuild so the
                # entry exists in library.json.
                if upload_category != "both":
                    _library_update_item(
                        library_dir(), fp.name,
                        lambda it, c=upload_category: it.update({"category": c})
                    )
                payload = json.dumps({"ok": True, "id": slug, "file": fp.name}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 500, f"upload failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_delete(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # DELETE /library/<name> — removes the file + its thumbnail (if any)
        # + regenerates library.json. Same path-traversal protections as the
        # GET handler. We only delete inside library_dir(); no risk of
        # walking out via dots or separators.
        if method == "DELETE" and target.split("?", 1)[0].startswith("/library/"):
            # v2.2.2 hardening: match the GET handler's filename
            # validation. The pre-2.2.2 DELETE path was missing three
            # things the GET path already had: URL-decoding (so
            # `DELETE /library/some%20file.png` 404'd instead of
            # working), the leading-dot rejection (`.hiddenfile` was
            # deletable), and the resolve().relative_to() symlink-
            # escape check.
            raw = target.split("?", 1)[0][len("/library/"):]
            try:
                name = urllib.parse.unquote(raw)
            except Exception:
                name = raw
            if (not name
                    or "/" in name or "\\" in name or ".." in name
                    or name.startswith(".")):
                http_error(writer, 400, "bad library filename")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                lib_root = library_dir().resolve()
                fp_resolved = (lib_root / name).resolve()
                try:
                    fp_resolved.relative_to(lib_root)
                except ValueError:
                    http_error(writer, 400, "library path escapes root")
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                lib = library_dir()
                fp = lib / name
                if fp.exists() and fp.is_file():
                    fp.unlink()
                # Also drop a sibling .thumb.png if present (matches our
                # generator's naming) — try both <name>.thumb.png and
                # <stem>.thumb.png since the file extension might differ.
                stem = fp.stem
                if stem.endswith(".thumb"): stem = stem[:-len(".thumb")]
                for cand in (lib / (stem + ".thumb.png"), lib / (fp.name + ".thumb")):
                    try:
                        if cand.exists(): cand.unlink()
                    except Exception: pass
                # v2.2.2: catalogue rebuild moved to executor — see the
                # v2.2.1 autocut / transform fix for the same rationale.
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None, _library_rebuild_catalogue, lib)
                payload = b'{"ok":true}'
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"delete failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_pin(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /library/pin — body is JSON {"file": "...", "pinned": bool}.
        # Toggles the pin flag on a library entry without re-scanning the
        # directory; the Configurator's right-click Pin/Unpin menu hits
        # this. Returns the updated entry.
        if method == "POST" and target.split("?", 1)[0] == "/library/pin":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 8192):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                file = str(req.get("file", ""))
                pinned = bool(req.get("pinned", False))
                if not file or "/" in file or "\\" in file or ".." in file:
                    http_error(writer, 400, "bad file name")
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                updated = _library_update_item(
                    library_dir(), file, lambda it: it.update({"pinned": pinned})
                )
                if updated is None:
                    http_error(writer, 404, f"library entry not found: {file}")
                else:
                    payload = json.dumps({"ok": True, "item": updated}).encode("utf-8")
                    head = (
                        "HTTP/1.1 200 OK\r\n"
                        "Content-Type: application/json\r\n"
                        f"Content-Length: {len(payload)}\r\n"
                        "Cache-Control: no-store\r\n"
                        "Connection: close\r\n\r\n"
                    ).encode()
                    writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 500, f"pin failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_category(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v1.6.1-beta: POST /library/category — body is JSON
        # {"file": "...", "category": "background"|"template"|"both"}.
        # Configurator's library tile context-menu writes this when
        # the user changes an item's role. Sanity-checked the same
        # way pin/reorder are.
        if method == "POST" and target.split("?", 1)[0] == "/library/category":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 8192):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                file = str(req.get("file", ""))
                cat = str(req.get("category", "both"))
                if cat not in ("background", "template", "both"):
                    cat = "both"
                if not file or "/" in file or "\\" in file or ".." in file:
                    http_error(writer, 400, "bad file name")
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                updated = _library_update_item(
                    library_dir(), file,
                    lambda it: it.update({"category": cat})
                )
                if updated is None:
                    http_error(writer, 404, f"library entry not found: {file}")
                else:
                    payload = json.dumps({"ok": True, "item": updated}).encode("utf-8")
                    head = (
                        "HTTP/1.1 200 OK\r\n"
                        "Content-Type: application/json\r\n"
                        f"Content-Length: {len(payload)}\r\n"
                        "Cache-Control: no-store\r\n"
                        "Connection: close\r\n\r\n"
                    ).encode()
                    writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 500, f"category update failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_transform(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v2.2.0-beta: POST /library/transform — body is JSON
        # {"file": "...", "op": "rotate90cw|rotate90ccw|rotate180|flipH|flipV"}.
        # In-place rotates / flips the WebP (and its .thumb / .4k
        # siblings if present) via Pillow's transpose primitives —
        # no quality loss because we keep the original colour mode +
        # quality setting. Pinned / category / tag state survive
        # because the file name doesn't change.
        if method == "POST" and target.split("?", 1)[0] == "/library/transform":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 1024):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                file = str(req.get("file", ""))
                op = str(req.get("op", ""))
                if not file or "/" in file or "\\" in file or ".." in file:
                    raise ValueError("bad file name")
                op_map = {
                    "rotate90cw":  Image.Transpose.ROTATE_270,
                    "rotate90ccw": Image.Transpose.ROTATE_90,
                    "rotate180":   Image.Transpose.ROTATE_180,
                    "flipH":       Image.Transpose.FLIP_LEFT_RIGHT,
                    "flipV":       Image.Transpose.FLIP_TOP_BOTTOM,
                }
                if op not in op_map:
                    raise ValueError(f"unknown op: {op}")
                lib = library_dir()
                fp = lib / file
                if not fp.exists() or not fp.is_file():
                    raise FileNotFoundError(file)
                # Apply the transpose to the main file + any sibling
                # variants the bundled wallpapers carry (thumb + 4K).
                stem = fp.stem
                ext = fp.suffix
                targets = [fp]
                for sib in (lib / f"{stem}.thumb{ext}",
                            lib / f"{stem}.4k{ext}"):
                    if sib.exists():
                        targets.append(sib)
                # v2.2.0-beta hotfix: the PIL transpose + WebP re-
                # encode (×3 variants for bundled wallpapers) used to
                # run synchronously inside this async handler — a 4K
                # bundled WebP at method=6 froze the bridge for tens
                # of seconds and tripped the client-side fetch timeout.
                # Move into the executor and drop method=6 → 4 (~5×
                # faster, near-identical quality).
                def _do_transform(targets_, op_kind):
                    for tgt in targets_:
                        im = Image.open(tgt)
                        mode = im.mode
                        im2 = im.transpose(op_kind)
                        save_kwargs = {}
                        if tgt.suffix.lower() == ".webp":
                            save_kwargs["quality"] = 88
                            save_kwargs["method"] = 4
                        im2.save(tgt, **save_kwargs)
                    # Refreshing the catalogue updates mtime fields
                    # the configurator uses for cache-buster URL
                    # parameters.
                    _library_rebuild_catalogue(lib)
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None, _do_transform, targets, op_map[op])
                payload = json.dumps({"ok": True}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 400, f"transform failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_openfolder(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v2.2.0-beta: POST /library/openfolder — opens the user's
        # library directory in Explorer. Tray menu + Library-tab hint
        # both call this. Pure os.startfile, no payload needed.
        if method == "POST" and target.split("?", 1)[0] == "/library/openfolder":
            try:
                lib = library_dir()
                lib.mkdir(parents=True, exist_ok=True)
                try:
                    os.startfile(str(lib))   # type: ignore[attr-defined]
                except AttributeError:
                    # Non-Windows dev fallback — bridge always runs on
                    # Windows in production, but keep the dev path alive.
                    pass
                payload = json.dumps({"ok": True,
                                      "path": str(lib)}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 500, f"open failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_packs_list(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v2.3.0-beta: GET /packs/list — proxies the discovery manifest
        # at https://delido.github.io/signalrgb-wallpaper/library-packs.json
        # so the Configurator's pack browser can list available
        # downloadable wallpaper packs. Pre-2.0.1 this endpoint hit
        # raw.githubusercontent.com directly; 2.3.0-beta moves it to
        # the GitHub Pages host because Pages traffic looks like
        # normal docs traffic to AV / firewall heuristics, while raw.
        # GHUserContent traffic is more often classified as binary
        # download. The manifest itself is plain JSON either way.
        if method == "GET" and target.split("?", 1)[0] == "/packs/list":
            try:
                loop = asyncio.get_event_loop()
                manifest_json = await loop.run_in_executor(
                    None, _packs_fetch_manifest)
                # Annotate each pack with "installed" + "installed_version"
                # so the UI can show "Update available" without a second
                # round-trip. Reads library.json directly.
                installed = _packs_installed_state(library_dir())
                try:
                    manifest = json.loads(manifest_json)
                except Exception:
                    manifest = {"schema": 1, "packs": []}
                for p in manifest.get("packs", []):
                    if not isinstance(p, dict):
                        continue
                    inst = installed.get(p.get("id"), 0)
                    p["installed_version"] = inst
                    p["installed"] = inst > 0
                payload = json.dumps(manifest).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except Exception as e:
                http_error(writer, 502, f"manifest fetch failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_packs_install(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v2.3.0-beta: POST /packs/install — body is JSON
        # {"pack_id": "...", "url": "...", "sha256": "...",
        #  "size_bytes": ..., "pack_version": ...}.
        # Downloads the ZIP, verifies SHA-256 against the supplied
        # digest, validates every entry is an image (no .exe / .dll /
        # .bat / .ps1 / etc. — defence in depth against a malicious
        # pack mid-stream), extracts the images into
        # %LOCALAPPDATA%\SignalRGBWallpaper\library\, then triggers
        # a catalogue rebuild. Long-running, runs entirely in the
        # executor so the event loop keeps serving other requests.
        if method == "POST" and target.split("?", 1)[0] == "/packs/install":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 4096):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                pack_id    = str(req.get("pack_id", "")).strip()
                pack_url   = str(req.get("url", "")).strip()
                pack_sha   = str(req.get("sha256", "")).strip().lower()
                pack_size  = int(req.get("size_bytes", 0))
                pack_ver   = int(req.get("pack_version", 1))
                # Lightweight input validation — the bridge talks
                # to a same-host trusted UI, but the manifest is
                # fetched from the public internet so we don't want
                # to follow an arbitrary URL or write to a
                # path-traversal-shaped pack_id either.
                if (not pack_id or not pack_url or not pack_sha
                        or "/" in pack_id or "\\" in pack_id
                        or ".." in pack_id
                        or len(pack_sha) != 64
                        or not pack_url.startswith("https://github.com/")):
                    raise ValueError("invalid pack descriptor")
                loop = asyncio.get_event_loop()
                report = await loop.run_in_executor(
                    None, _packs_install,
                    pack_id, pack_url, pack_sha, pack_size, pack_ver)
                payload = json.dumps({"ok": True, **report}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 400, f"pack install failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_packs_uninstall(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v2.3.0-beta.1: POST /packs/uninstall — body is JSON
        # {"pack_id": "..."}. Walks library.json, removes every
        # file (+ siblings: .thumb.*, .4k.*) whose entry carries
        # pack == pack_id, then rebuilds the catalogue. User-
        # uploaded items without a pack stamp are never touched.
        # Runs in the executor.
        if method == "POST" and target.split("?", 1)[0] == "/packs/uninstall":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 256):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                pack_id = str(req.get("pack_id", "")).strip()
                if (not pack_id or "/" in pack_id or "\\" in pack_id
                        or ".." in pack_id):
                    raise ValueError("invalid pack_id")
                loop = asyncio.get_event_loop()
                report = await loop.run_in_executor(
                    None, _packs_uninstall, pack_id)
                payload = json.dumps({"ok": True, **report}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 400, f"pack uninstall failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_tags(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v1.7.5: POST /library/tags — body is JSON
        # {"file": "...", "tags": ["cyberpunk", "neon", ...]}. Mirrors
        # the /library/category and /library/pin patterns. Tags get
        # length-capped (32 chars each) + count-capped (24 per item)
        # so a runaway client can't bloat library.json.
        if method == "POST" and target.split("?", 1)[0] == "/library/tags":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 8192):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                file = str(req.get("file", ""))
                raw_tags = req.get("tags") or []
                if not isinstance(raw_tags, list):
                    raw_tags = []
                # Normalise: trim, lowercase, dedup, cap length + count.
                seen: set[str] = set()
                tags: list[str] = []
                for tg in raw_tags:
                    if not isinstance(tg, str):
                        continue
                    norm = tg.strip().lower()[:32]
                    if norm and norm not in seen:
                        seen.add(norm)
                        tags.append(norm)
                        if len(tags) >= 24:
                            break
                if not file or "/" in file or "\\" in file or ".." in file:
                    http_error(writer, 400, "bad file name")
                    try: await writer.drain()
                    except Exception: pass
                    try: writer.close()
                    except Exception: pass
                    return
                def _apply_tags(it, _tags=tags):
                    if _tags:
                        it["tags"] = _tags
                    else:
                        # Empty list = remove the field entirely. Cleaner
                        # library.json + matches "no tag info" semantics.
                        it.pop("tags", None)
                updated = _library_update_item(
                    library_dir(), file, _apply_tags
                )
                if updated is None:
                    http_error(writer, 404, f"library entry not found: {file}")
                else:
                    payload = json.dumps({"ok": True, "item": updated}).encode("utf-8")
                    head = (
                        "HTTP/1.1 200 OK\r\n"
                        "Content-Type: application/json\r\n"
                        f"Content-Length: {len(payload)}\r\n"
                        "Cache-Control: no-store\r\n"
                        "Connection: close\r\n\r\n"
                    ).encode()
                    writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 500, f"tags update failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_library_reorder(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /library/reorder — body is JSON {"order": ["a.png", "b.png", ...]}.
        # Assigns sequential `order` indices to matching entries. The
        # Configurator drags-and-drops tiles in the Library strip and
        # POSTs the new order here.
        if method == "POST" and target.split("?", 1)[0] == "/library/reorder":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 65536):
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                req = json.loads(body.decode("utf-8"))
                raw_order = req.get("order", [])
                if not isinstance(raw_order, list):
                    raise ValueError("`order` must be a list")
                order = []
                for f in raw_order:
                    s = str(f)
                    if not s or "/" in s or "\\" in s or ".." in s:
                        raise ValueError(f"bad file name in order: {s!r}")
                    order.append(s)
                n = _library_apply_order(library_dir(), order)
                payload = json.dumps({"ok": True, "applied": n}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except Exception as e:
                http_error(writer, 500, f"reorder failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_backup(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # GET /backup — stream a ZIP of every piece of user state
        # (config.json + library/ + screens/). Browser-driven download.
        if method == "GET" and target.split("?", 1)[0] == "/backup":
            try:
                bridge_runtime = getattr(self, "bridge_runtime", None) or self
                data = bridge_runtime.build_backup_zip()
                stamp = time.strftime("%Y%m%d-%H%M%S")
                filename = f"signalrgb-wallpaper-backup-{stamp}.zip"
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/zip\r\n"
                    f"Content-Length: {len(data)}\r\n"
                    f"Content-Disposition: attachment; filename=\"{filename}\"\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + data)
            except Exception as e:
                http_error(writer, 500, f"backup failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_restore(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # POST /restore — body is the raw ZIP. Replaces config.json,
        # merges library/ + screens/ files on top of the existing dirs,
        # then pushes fresh settings to every connected wallpaper page.
        if method == "POST" and target.split("?", 1)[0] == "/restore":
            try:
                content_length = int(headers.get(b"content-length", b"0") or 0)
            except ValueError:
                content_length = 0
            if not (0 < content_length <= 100 * 1024 * 1024):  # 100 MB cap
                http_error(writer, 400, f"bad content-length: {content_length}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                body = await reader.readexactly(content_length)
                bridge_runtime = getattr(self, "bridge_runtime", None) or self
                # v2.2.2: ZIP extraction + per-file writes + library
                # rebuild used to run on the event loop. A 100 MB
                # backup restore froze the bridge for 5-30 s; every
                # WS ping / Configurator request stalled. Push the
                # whole thing into the default executor.
                loop = asyncio.get_event_loop()
                report = await loop.run_in_executor(
                    None, bridge_runtime.restore_backup_zip, body)
                payload = json.dumps({"ok": True, **report}).encode("utf-8")
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(payload)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + payload)
            except asyncio.IncompleteReadError:
                http_error(writer, 400, "incomplete body")
            except ValueError as e:
                http_error(writer, 400, f"restore rejected: {e}")
            except Exception as e:
                http_error(writer, 500, f"restore failed: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_help(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # In-browser help page — scenario-based walkthroughs (1/2/3/4
        # monitors × Lively / Wallpaper Engine). Static HTML; pulls the
        # active language from /config like the Builder does. Images
        # under /help/images/* served from a sibling folder so the
        # maintainer can drop screenshots in by hand.
        if method == "GET" and target.split("?", 1)[0] in ("/help", "/help/"):
            try:
                help_path = _resource_path("help.html")
                data = help_path.read_bytes()
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: text/html; charset=utf-8\r\n"
                    f"Content-Length: {len(data)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + data)
            except FileNotFoundError:
                http_error(writer, 500, "help.html not bundled with this build")
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_help_images(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""
        # /help/images/<file> — optional screenshots the maintainer can
        # drop into wallpaper_bridge/help_assets/ (dev) or
        # %LOCALAPPDATA%\SignalRGBWallpaper\help_images\ (post-install).
        # Path-traversal protected like /library.
        if method == "GET" and target.split("?", 1)[0].startswith("/help/images/"):
            name = target.split("?", 1)[0][len("/help/images/"):]
            if not name or "/" in name or "\\" in name or ".." in name:
                http_error(writer, 400, "bad help-image filename")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return
            try:
                # Prefer the user-writable %LOCALAPPDATA% copy so users can
                # add their own screenshots without rebuilding the bridge.
                user_dir = config_path().parent / "help_images"
                dev_dir  = BRIDGE_DIR / "help_assets"
                fp = None
                for cand in (user_dir / name, dev_dir / name):
                    if cand.exists() and cand.is_file():
                        fp = cand; break
                if fp is None:
                    http_error(writer, 404, "help image not found")
                else:
                    body = fp.read_bytes()
                    ct, _ = mimetypes.guess_type(str(fp))
                    if not ct: ct = "application/octet-stream"
                    head = (
                        "HTTP/1.1 200 OK\r\n"
                        f"Content-Type: {ct}\r\n"
                        f"Content-Length: {len(body)}\r\n"
                        "Cache-Control: public, max-age=86400\r\n"
                        "Connection: close\r\n\r\n"
                    ).encode()
                    writer.write(head + body)
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_configurator(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # In-browser configurator — replaces the tray's per-screen widget /
        # effect submenus with a rich tabbed UI. Same WS protocol as the
        # wallpaper page; sends `setting-update` / `widget-*` commands.
        if method == "GET" and target.split("?", 1)[0] in ("/configurator", "/configurator/"):
            try:
                cfg_path = _resource_path("configurator.html")
                data = cfg_path.read_bytes()
                head = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: text/html; charset=utf-8\r\n"
                    f"Content-Length: {len(data)}\r\n"
                    "Cache-Control: no-store\r\n"
                    "Connection: close\r\n\r\n"
                ).encode()
                writer.write(head + data)
            except FileNotFoundError:
                http_error(writer, 500, "configurator.html not bundled with this build")
            except Exception as e:
                http_error(writer, 500, f"server error: {e}")
            try: await writer.drain()
            except Exception: pass
            try: writer.close()
            except Exception: pass
            return

    async def _route_wallpaper_assets(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # ── /wallpaper (live-preview path, v1.2-dev) ──
        # Serves wallpaper/index.html + its sibling assets from inside
        # the bridge so the Configurator can embed the actual wallpaper
        # page as an iframe (live edit-see-result instead of the
        # schematic drag-area we had before). Lively / WE keep loading
        # the wallpaper from their own extracted copies — this route
        # only exists for in-browser preview.
        if method == "GET":
            tgt = target.split("?", 1)[0]
            if tgt in ("/wallpaper", "/wallpaper/"):
                tgt = "/wallpaper/index.html"
            # /ui/ holds the scripts and styles of the Configurator and
            # the Builder; same rules as the wallpaper's own files.
            root = next((r for r in ("wallpaper", "ui") if tgt.startswith(f"/{r}/")), None)
            if root:
                rel = tgt[len(root) + 2:]
                # Reject any path-traversal attempts. Allow only ASCII
                # word chars + dot + slash + dash so we don't accidentally
                # become a file-system browser.
                if ".." in rel or not all(c.isalnum() or c in "._/-" for c in rel):
                    http_error(writer, 400, "bad path")
                else:
                    try:
                        asset = _resource_path(root) / rel
                        if not asset.is_file():
                            http_error(writer, 404, "not found")
                        else:
                            ctype = mimetypes.guess_type(str(asset))[0] or "application/octet-stream"
                            data = asset.read_bytes()
                            # Text-ish payloads get a charset so the
                            # browser doesn't second-guess; binary
                            # (images, fonts) just gets the bare type.
                            is_text = (ctype.startswith("text/")
                                       or ctype.endswith("/json")
                                       or ctype.endswith("/javascript")
                                       or ctype.endswith("/xml"))
                            ctype_h = f"{ctype}; charset=utf-8" if is_text else ctype
                            head = (
                                "HTTP/1.1 200 OK\r\n"
                                f"Content-Type: {ctype_h}\r\n"
                                f"Content-Length: {len(data)}\r\n"
                                "Cache-Control: no-store\r\n"
                                "Connection: close\r\n\r\n"
                            )
                            writer.write(head.encode() + data)
                    except Exception as e:
                        http_error(writer, 500, f"server error: {e}")
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return

    async def _route_plugins(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v1.5.0-beta plugin API: serve plugin assets under
        # /plugins/<name>/<rel>. The PluginRegistry's resolve_asset
        # refuses anything that escapes the plugin's own folder.
        # Files are served with a strict CSP so a plugin can't
        # exfiltrate to arbitrary origins via fetch / XHR. The
        # sandbox attribute on the iframe in the wallpaper page is
        # the primary isolation; CSP is belt + braces.
        if (method == "GET"
                and target.split("?", 1)[0].startswith("/plugins/")):
            parts = target.split("?", 1)[0].split("/")
            # ["", "plugins", "<name>", *rest]
            if len(parts) >= 4 and parts[2]:
                plug_name = parts[2]
                rel = "/".join(parts[3:]) or "widget.html"
                reg = getattr(self, "plugin_registry", None)
                if reg is None:
                    http_error(writer, 503,
                               "plugin registry not wired",
                               request_headers=headers)
                else:
                    asset = reg.resolve_asset(plug_name, rel)
                    if asset is None:
                        http_error(writer, 404, "plugin asset not found",
                                   request_headers=headers)
                    else:
                        try:
                            data = asset.read_bytes()
                            ctype = (mimetypes.guess_type(str(asset))[0]
                                     or "application/octet-stream")
                            head_b = (
                                "HTTP/1.1 200 OK\r\n"
                                f"Content-Type: {ctype}\r\n"
                                f"Content-Length: {len(data)}\r\n"
                                "Cache-Control: no-store\r\n"
                                "Content-Security-Policy: "
                                "default-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data:; "
                                "connect-src 'self'\r\n"
                                f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
                                "Connection: close\r\n\r\n"
                            ).encode()
                            writer.write(head_b + data)
                        except Exception as e:
                            http_error(writer, 500,
                                       f"plugin asset read failed: {e}",
                                       request_headers=headers)
                try: await writer.drain()
                except Exception: pass
                try: writer.close()
                except Exception: pass
                return

    async def _route_api_openapi_json(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""

        # v1.5.0-beta: REST API + OpenAPI. All /api/v1/* routes go
        # through `_handle_api_request` which enforces token auth on
        # non-loopback requests (loopback bypasses so the local
        # Configurator + same-host HA work without configuration).
        # /api/openapi.json is served public so clients can fetch the
        # spec without auth.
        clean_target = target.split("?", 1)[0]
        if clean_target == "/api/openapi.json":
            await self._serve_openapi_spec(writer, headers)
            return

    async def _route_api_v1(self, method, target, headers, reader, writer):
        """Split out of handle_client. Answers the request and
        closes the writer, or leaves it open for the next route."""
        clean_target = target.split("?", 1)[0]
        if clean_target.startswith("/api/v1/"):
            # Pull the request body when present — the handler picks
            # the routes that actually need it.
            body = b""
            try:
                content_length = int(headers.get("content-length") or "0")
            except ValueError:
                content_length = 0
            if content_length > 0 and content_length < 1_048_576:
                try:
                    body = await reader.readexactly(content_length)
                except Exception:
                    body = b""
            await self._handle_api_request(reader, writer, method,
                                            clean_target, target,
                                            headers, body)
            return

    # ── v1.5.0-beta REST API ────────────────────────────────────────────

    def _is_loopback_request(self, writer) -> bool:
        """True iff the request arrived over a 127.0.0.1 / ::1 socket.
        WS_HOST is currently bound to 127.0.0.1 so this is always
        True today; kept as a separate helper so a future LAN-binding
        opt-in still has the right gate available."""
        try:
            peer = writer.get_extra_info("peername")
            if peer is None:
                return True
            host = str(peer[0])
            return host in ("127.0.0.1", "::1", "0:0:0:0:0:0:0:1")
        except Exception:
            return True

    def _check_api_auth(self, writer, headers: dict) -> bool:
        """Loopback requests bypass; remote requests need a valid
        `Authorization: Bearer <apiToken>` header. The token lives
        under `config.apiToken` and is auto-generated on first run."""
        if self._is_loopback_request(writer):
            return True
        runtime = getattr(self, "bridge_runtime", None)
        if runtime is None:
            return False
        expected = ""
        try:
            with runtime.config_lock:
                expected = str(runtime.config.get("apiToken") or "")
        except Exception:
            return False
        if not expected:
            return False
        auth = (headers.get("authorization") or "").strip()
        if not auth.lower().startswith("bearer "):
            return False
        return auth.split(" ", 1)[1].strip() == expected

    async def _send_json(self, writer, headers: dict,
                        status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        head = (
            f"HTTP/1.1 {status} {'OK' if 200 <= status < 300 else 'Error'}\r\n"
            "Content-Type: application/json\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Cache-Control: no-store\r\n"
            f"Access-Control-Allow-Origin: {_acao(headers)}\r\n"
            "Access-Control-Allow-Headers: Authorization, Content-Type\r\n"
            "Connection: close\r\n\r\n"
        ).encode()
        writer.write(head + body)
        try: await writer.drain()
        except Exception: pass
        try: writer.close()
        except Exception: pass

    async def _serve_openapi_spec(self, writer, headers: dict) -> None:
        """Minimal OpenAPI 3.1 surface for the v1 endpoints. Hand-
        written rather than introspected so it stays accurate when
        endpoints change — the surface is small enough to maintain
        manually + a generated spec would mean depending on FastAPI
        or similar, neither of which we ship."""
        spec = {
            "openapi": "3.1.0",
            "info": {
                "title": "SignalRGB Wallpaper Bridge API",
                "version": "1",
                "description": (
                    "Local-only HTTP API exposed by the SignalRGB "
                    "Wallpaper Bridge on 127.0.0.1:17320. All "
                    "endpoints under /api/v1 require an "
                    "`Authorization: Bearer <apiToken>` header "
                    "when accessed over a non-loopback socket; "
                    "loopback bypasses auth so the Configurator + "
                    "same-host integrations work out of the box. "
                    "The token lives under config.apiToken and is "
                    "shown / regenerable from the Configurator's "
                    "System card."
                ),
            },
            "servers": [{"url": f"http://{WS_HOST}:{WS_PORT}"}],
            "components": {
                "securitySchemes": {
                    "bearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                    },
                },
            },
            "security": [{"bearerAuth": []}],
            "paths": {
                "/api/v1/info": {
                    "get": {
                        "summary": "Bridge version + capabilities",
                        "responses": {"200": {"description": "OK"}},
                    },
                },
                "/api/v1/auth/verify": {
                    "post": {
                        "summary": "Verify the supplied token works",
                        "responses": {
                            "200": {"description": "Authorised"},
                            "401": {"description": "Bad / missing token"},
                        },
                    },
                },
                "/api/v1/screens": {
                    "get": {
                        "summary": "List all bridge screens with summary",
                        "responses": {"200": {"description": "OK"}},
                    },
                },
                "/api/v1/screens/{n}/settings": {
                    "get": {
                        "summary": "Read per-screen settings",
                        "parameters": [
                            {"name": "n", "in": "path", "required": True,
                             "schema": {"type": "integer",
                                        "minimum": 0,
                                        "maximum": N_SCREENS - 1}},
                        ],
                        "responses": {"200": {"description": "OK"}},
                    },
                },
                "/api/v1/screens/{n}/preset/{slot}/apply": {
                    "post": {
                        "summary": "Apply preset slot to a screen",
                        "parameters": [
                            {"name": "n", "in": "path", "required": True,
                             "schema": {"type": "integer"}},
                            {"name": "slot", "in": "path", "required": True,
                             "schema": {"type": "integer", "minimum": 0,
                                        "maximum": PRESET_SLOTS - 1}},
                        ],
                        "responses": {
                            "200": {"description": "Applied"},
                            "404": {"description": "Screen / slot invalid"},
                        },
                    },
                },
                "/api/v1/screens/{n}/pause": {
                    "post": {
                        "summary": "Set manual pause state for the bridge",
                        "requestBody": {
                            "content": {"application/json": {"schema": {
                                "type": "object",
                                "properties": {
                                    "paused": {"type": "boolean"},
                                },
                            }}},
                        },
                        "responses": {"200": {"description": "OK"}},
                    },
                },
                "/api/v1/profiles": {
                    "get": {"summary": "List per-app profile rules"},
                },
                "/api/v1/plugins": {
                    "get": {
                        "summary": "List third-party widget plugins discovered "
                                   "in %LOCALAPPDATA%\\SignalRGBWallpaper\\plugins\\",
                    },
                },
            },
        }
        await self._send_json(writer, headers, 200, spec)

    async def _handle_api_request(self, reader, writer,
                                    method: str, route: str,
                                    target_raw: str,
                                    headers: dict, body: bytes) -> None:
        """Dispatch /api/v1/* requests. Keeps each route tiny so
        future additions / removals stay self-contained."""
        if not self._check_api_auth(writer, headers):
            await self._send_json(writer, headers, 401, {
                "error": "auth required",
                "hint": "send `Authorization: Bearer <apiToken>` "
                        "(token is shown in the Configurator's "
                        "System card)",
            })
            return
        runtime = getattr(self, "bridge_runtime", None)
        if runtime is None:
            await self._send_json(writer, headers, 503, {
                "error": "bridge runtime not wired",
            })
            return

        # GET /api/v1/info
        if method == "GET" and route == "/api/v1/info":
            await self._send_json(writer, headers, 200, {
                "appVersion":       APP_VERSION,
                "wallpaperVersion": WALLPAPER_VERSION,
                "screenCount":      int(self.get_screen_count()),
                "maxScreens":       N_SCREENS,
                "presetSlots":      PRESET_SLOTS,
                "capabilities":     [
                    "presets", "profiles", "openrgbOutput",
                    "openrgbInput", "sacnOutput", "sacnInput",
                    "spatialMapping", "mqttBridge", "plugins",
                ],
            })
            return

        # POST /api/v1/auth/verify
        if method == "POST" and route == "/api/v1/auth/verify":
            await self._send_json(writer, headers, 200, {"ok": True})
            return

        # GET /api/v1/screens
        if method == "GET" and route == "/api/v1/screens":
            sc = int(self.get_screen_count())
            screens = []
            for n in range(N_SCREENS):
                try:
                    s = self.get_settings(n)
                    screens.append({
                        "index":    n,
                        "active":   n < sc,
                        "viewportW": s.get("viewportW"),
                        "viewportH": s.get("viewportH"),
                        "mirrorOf":  s.get("mirrorOf"),
                        "bgImage":   s.get("bgImage"),
                    })
                except Exception:
                    screens.append({"index": n, "active": n < sc})
            await self._send_json(writer, headers, 200, {"screens": screens})
            return

        # GET /api/v1/screens/<n>/settings
        m = re.match(r"^/api/v1/screens/(\d+)/settings$", route)
        if m and method == "GET":
            n = int(m.group(1))
            if not 0 <= n < N_SCREENS:
                await self._send_json(writer, headers, 404,
                                       {"error": "screen out of range"})
                return
            try:
                await self._send_json(writer, headers, 200,
                                       self.get_settings(n))
            except Exception as e:
                await self._send_json(writer, headers, 500,
                                       {"error": str(e)})
            return

        # POST /api/v1/screens/<n>/preset/<slot>/apply
        m = re.match(r"^/api/v1/screens/(\d+)/preset/(\d+)/apply$", route)
        if m and method == "POST":
            n = int(m.group(1)); slot = int(m.group(2))
            if not 0 <= n < N_SCREENS:
                await self._send_json(writer, headers, 404,
                                       {"error": "screen out of range"})
                return
            if not 0 <= slot < PRESET_SLOTS:
                await self._send_json(writer, headers, 404,
                                       {"error": "slot out of range"})
                return
            try:
                result = runtime.apply_preset(n, slot)
                if result is None:
                    await self._send_json(writer, headers, 409, {
                        "error": "preset slot empty / screen mirrored",
                    })
                else:
                    await self._send_json(writer, headers, 200,
                                           {"ok": True})
            except Exception as e:
                await self._send_json(writer, headers, 500,
                                       {"error": str(e)})
            return

        # POST /api/v1/screens/<n>/pause   { "paused": bool }
        m = re.match(r"^/api/v1/screens/(\d+)/pause$", route)
        if m and method == "POST":
            try:
                payload = json.loads(body or b"{}")
            except Exception:
                payload = {}
            paused = bool(payload.get("paused", True))
            try:
                runtime.set_manual_pause(paused)
                await self._send_json(writer, headers, 200,
                                       {"paused": paused})
            except Exception as e:
                await self._send_json(writer, headers, 500,
                                       {"error": str(e)})
            return

        # GET /api/v1/profiles
        if method == "GET" and route == "/api/v1/profiles":
            try:
                with runtime.config_lock:
                    profiles = copy.deepcopy(runtime.config.get("profiles") or [])
                await self._send_json(writer, headers, 200,
                                       {"profiles": profiles})
            except Exception as e:
                await self._send_json(writer, headers, 500,
                                       {"error": str(e)})
            return

        # GET /api/v1/sacn/discovered — list senders + their universes
        if method == "GET" and route == "/api/v1/sacn/discovered":
            provider = getattr(self, "sacn_input_provider", None)
            if provider is None:
                await self._send_json(writer, headers, 200,
                                       {"senders": []})
                return
            try:
                await self._send_json(writer, headers, 200,
                                       {"senders": provider.get_discovered()})
            except Exception as e:
                await self._send_json(writer, headers, 500,
                                       {"error": str(e)})
            return

        # GET /api/v1/plugins  — defined by PluginRegistry below
        if method == "GET" and route == "/api/v1/plugins":
            reg = getattr(self, "plugin_provider", None)
            if reg is None:
                await self._send_json(writer, headers, 200,
                                       {"plugins": []})
                return
            try:
                await self._send_json(writer, headers, 200,
                                       {"plugins": reg.list_plugins()})
            except Exception as e:
                await self._send_json(writer, headers, 500,
                                       {"error": str(e)})
            return

        # CORS preflight for the entire API surface
        if method == "OPTIONS" and route.startswith("/api/v1/"):
            await self._send_json(writer, headers, 200, {})
            return

        await self._send_json(writer, headers, 404,
                               {"error": "unknown route",
                                "route": route, "method": method})
