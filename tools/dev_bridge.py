"""Run the working copy next to the installed bridge.

    python tools/dev_bridge.py [--port 17399] [--seconds 60]

Starts the bridge without tray on its own port, with a COPY of the real
config in a temporary folder and all network outputs switched off, so
nothing it does reaches the real setup. Look at it in a browser, or with
`node tools/ui_shot.mjs --bridge 17399`. The log goes to the temporary
folder printed at the start.
"""
import argparse
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import time

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=17399)
ap.add_argument("--seconds", type=float, default=0, help="stop by itself after this time")
a = ap.parse_args()

real = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "SignalRGBWallpaper"
home = pathlib.Path(tempfile.mkdtemp(prefix="dev-bridge-"))
(home / "SignalRGBWallpaper").mkdir()
if (real / "config.json").is_file():
    shutil.copy2(real / "config.json", home / "SignalRGBWallpaper")
os.environ["LOCALAPPDATA"] = str(home)
os.environ["SIGNALRGB_WP_PORT"] = str(a.port)
print(f"http://127.0.0.1:{a.port}/configurator  (data: {home})", flush=True)

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "wallpaper_bridge"))
import bridge  # noqa: E402 redirects stdout into the log
from app.config import load_config  # noqa: E402
from app.i18n import init_language  # noqa: E402
from app.runtime import BridgeRuntime  # noqa: E402

cfg = load_config()
for key in ("openrgbOutput", "openrgbSdkServer", "sacnOutput", "mqttBridge"):
    if isinstance(cfg.get(key), dict):
        cfg[key]["enabled"] = False
cfg["presetHotkeysEnabled"] = False
cfg["lastSeenAppVersion"] = bridge.APP_VERSION     # no "What's new" window
init_language(cfg)
BridgeRuntime(cfg, threading.Lock()).start()
end = time.monotonic() + a.seconds if a.seconds else float("inf")
try:
    while time.monotonic() < end:
        time.sleep(0.5)
except KeyboardInterrupt:
    pass
os._exit(0)
