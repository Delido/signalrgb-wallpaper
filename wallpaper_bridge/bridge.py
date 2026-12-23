"""
SignalRGB Desktop Wallpaper — bridge + tray + per-screen settings.

Single-process daemon with three concurrent jobs:

  1. asyncio loop (daemon thread)
        - UDP listener  :17320  (one datagram per frame from the plugin)
        - WebSocket fan-out :17320/?screen=N  (one route per monitor)
        - HTTP image proxy :17320/image?path=…  (CEF file:// workaround)
     Each datagram is tagged with a screen-index byte; matching WS clients
     get the raw datagram as a binary frame, others get nothing.
     On WS upgrade we also send the current per-screen settings as a JSON
     text frame so the page can apply background / layout / glow before
     the first paint.

  2. pystray tray icon (main thread, blocks on Win32 message pump)
        - Opens the browser Configurator (/configurator) and Builder
          (/builder), quick widget / effect toggles, updates, quit.
        - The About and Status windows are small tkinter dialogs, each
          on its own thread. All real settings live in the browser UI,
          which writes config.json and live-pushes to the pages.

Config lives at %LOCALAPPDATA%\\SignalRGBWallpaper\\config.json.

Wire format (UDP, one frame per datagram):
  bytes 0..1   magic "SR"  (0x53 0x52)
  byte  2      screen index (u8)
  bytes 3..4   width  (u16 big-endian)
  bytes 5..6   height (u16 big-endian)
  bytes 7..    width*height RGB triplets, row-major
"""

from __future__ import annotations

# First: redirects stdout / stderr into the log file.
import app.env  # noqa: F401,E402  isort: skip

from pathlib import Path
import os
import threading
import time

from app.config import load_config
from app.env import WS_HOST, WS_PORT
from app.i18n import init_language
from app.library import _library_rebuild_catalogue, library_dir
from app.runtime import BridgeRuntime
from app.tray import TrayApp, _HAS_TRAY, _TRAY_IMPORT_ERROR

# Not used here: the names tests, CI and tools/ read from this module.
from app.broadcaster import Broadcaster, _frame_max_delta  # noqa: F401
from app.config import save_config  # noqa: F401
from app.env import UDP_PORT  # noqa: F401
from app.release_notes import RELEASE_NOTES  # noqa: F401
from app.schema import DEFAULT_SCREEN_SETTINGS  # noqa: F401
from app.signalrgb_sensors import (  # noqa: F401
    SIGNALRGB_SENSOR_PAUSE_GRACE_S,
    SensorSources,
    SignalRgbWebPipePoller,
    _SENSOR_AUTO_ROLES,
    _resolve_auto_sensor,
)
from app.sources import UdpReceiver  # noqa: F401
from app.tray import pystray, tk  # noqa: F401
from app.version import APP_VERSION  # noqa: F401
from app.win_state import _MONITORINFO, _is_fullscreen_active, _user32, wintypes  # noqa: F401
from app.wire import (  # noqa: F401
    PONG_SENTINEL,
    _ALLOWED_HTTP_ORIGINS,
    _acao,
    parse_http_headers,
    read_client_text_frame,
)


# ============================================================================
# Main
# ============================================================================

def main():
    config = load_config()
    init_language(config)
    config_lock = threading.Lock()

    # Rebuild the library catalogue from the directory contents on every
    # startup. The installer copies its bundled `library.json` over the
    # user's, which lists only the starter wallpapers — without this
    # step, user-uploaded PNGs (still on disk) wouldn't appear in the
    # Configurator strip until the next upload/delete forces a rebuild.
    # `_library_rebuild_catalogue` preserves pin/order/addedAt for any
    # entries that survived the overwrite, so this is safe to run
    # unconditionally.
    try:
        _library_rebuild_catalogue(library_dir())
    except Exception as e:
        print(f"[library] startup rebuild failed: {e}")

    bridge = BridgeRuntime(config, config_lock)
    bridge.start()

    if not _HAS_TRAY:
        # No GUI stack — tkinter, pystray or ImageTk failed to import.
        # On Windows that should never happen and is worth saying loudly;
        # on Linux it is the expected state until the tray gets a native
        # equivalent, and the browser Configurator is the primary UI
        # there anyway.
        #
        # bridge.tray must not be left as None: the Configurator's
        # `system-action` WS commands call through it, and None would
        # turn a harmless "reload config" click into an AttributeError
        # deep in a handler. A stub that ignores unknown attributes
        # keeps those paths inert instead of fatal.
        print(f"[tray] unavailable ({_TRAY_IMPORT_ERROR}) — running headless")
        print(f"[tray] Configurator: http://{WS_HOST}:{WS_PORT}/configurator")

        class _NoTray:
            """Absorbs every tray call as a no-op. See above."""
            def __getattr__(self, name):
                def _noop(*a, **kw):
                    print(f"[tray] {name}() ignored — no tray on this platform")
                    return None
                return _noop

        bridge.tray = _NoTray()
        try:
            threading.Event().wait()      # park the main thread
        except KeyboardInterrupt:
            print("[tray] interrupted — shutting down")
        return

    tray = TrayApp(bridge, config, config_lock)
    # v1.2.1: hand the tray reference back to the bridge so the
    # Configurator's System-section `system-action` WS commands
    # can invoke the same maintenance handlers the tray's Advanced
    # submenu used to call (reload-config / reload-wallpapers /
    # reimport-bundles / check-updates-now / open-releases).
    bridge.tray = tray

    # ── Auto-chain marker check (v1.1.5+) ──
    # If the tray's "Download + install update" path queued a
    # post-update re-import, do it now. Wrapping in a 5 s delay
    # so the tray icon is up + the wallpaper pages have time to
    # reconnect before we shell out to PowerShell — the user gets
    # to see "I'm running" before the script's progress dialog
    # appears.
    try:
        cfg_dir = Path(os.environ.get("LOCALAPPDATA",
            str(Path.home() / "AppData" / "Local"))) / "SignalRGBWallpaper"
        marker = cfg_dir / ".pending-reimport"
        if marker.exists():
            print(f"[startup] re-import marker found at {marker} — scheduling auto-chain")
            def _run_pending_reimport():
                time.sleep(5)
                try:
                    tray._reimport_bundles(None, None)
                except Exception as e:
                    print(f"[startup] auto-chain reimport failed: {e}")
                try:
                    marker.unlink()
                except Exception:
                    pass
            threading.Thread(target=_run_pending_reimport,
                             daemon=True, name="auto-chain-reimport").start()
    except Exception as e:
        print(f"[startup] marker check failed (non-fatal): {e}")

    tray.run()  # blocks on Win32 message pump


if __name__ == "__main__":
    main()
