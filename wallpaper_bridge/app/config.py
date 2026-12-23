"""config.json: location, defaults, migration, load and save."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from .schema import CONFIG_VERSION, DEFAULT_SCREEN_SETTINGS, N_SCREENS, PRESET_SLOTS


# ============================================================================
# Config: load / save / defaults
# ============================================================================

def config_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    folder = Path(base) / "SignalRGBWallpaper"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "config.json"


def screens_dir() -> Path:
    """Where builder-uploaded backgrounds get persisted, one file per
    screen with a unix-millis timestamp suffix so the browser can't cache
    a stale image after re-upload."""
    p = config_path().parent / "screens"
    p.mkdir(parents=True, exist_ok=True)
    return p


# v2.0.1: in-bridge Wallpaper-Pack downloader removed. The
# urlopen + zipfile.extractall pattern triggered Defender's
# Wacatac.B!ml heuristic on unsigned binaries. The packs still
# exist as GitHub release assets — users download the ZIPs
# manually from the URL the Configurator surfaces and drop
# the contents into %LOCALAPPDATA%\SignalRGBWallpaper\library\.
# The bridge's rebuild picks them up on the next /library/list.


def default_config() -> dict:
    return {
        "version": CONFIG_VERSION,
        "screenCount": 1,         # plugin polls /config and announces this many controllers
        "fullscreenPause": True,  # auto-pause glow when a fullscreen app is active
        "updateCheckEnabled": True,
        "allowBetas":         False,   # include GitHub prerelease tags in update checks
        "language":           "auto",  # "auto" | "en" | "de" — UI language
        # v2.3.1: tracks which APP_VERSION the user has already seen
        # release-notes for. After an auto-update, the Configurator
        # compares APP_VERSION against this and pops the "What's new"
        # modal once when they don't match, then writes the current
        # APP_VERSION back here. Empty default → modal fires on
        # first launch after upgrading (or on a fresh install).
        "lastSeenAppVersion": "",
        # Global Ctrl+Shift+1..4 → apply preset slot 1..4 on every active
        # screen. Disabled by default so we don't grab shortcuts the user
        # might already have wired up; tray menu flips it on.
        "presetHotkeysEnabled": False,
        # Per-app / per-game profile rules. ProfileWatcher polls
        # GetForegroundWindow every 1 s; matching rules swap the
        # target screen's preset and revert when the foreground
        # changes away. List of dicts (see ProfileWatcher).
        "profiles": [],
        # v1.4.0-beta: OpenRGB output channel. When enabled, the bridge
        # connects to OpenRGB's network SDK (default 127.0.0.1:6742)
        # and pushes the source-screen's averaged glow colour to every
        # enumerated OpenRGB device at 30 Hz. Disabled by default so
        # users who don't run OpenRGB pay nothing.
        # v1.6.2-beta: OpenRGB-SDK *server* — the inverse of the
        # `openrgbOutput` channel above. When enabled, the bridge
        # listens on `port` and exposes one virtual matrix device per
        # screen to any OpenRGB GUI / SDK client that connects. The
        # client can apply OpenRGB's built-in effects (Rainbow Wave,
        # Breathing, Audio Visualizer, …) and the resulting LED writes
        # flow back into the wallpaper as a colour source. Off by
        # default — opt-in via the Configurator's Integrations tab.
        # Port 6743 sidesteps the inevitable conflict with a running
        # OpenRGB GUI server on 6742; users who pick a different port
        # can override here.
        "openrgbSdkServer": {
            "enabled":  False,
            # v1.6.4-beta: default to loopback. Earlier "0.0.0.0"
            # default exposed the SDK server to the whole LAN — anyone
            # on the same network could enumerate + drive the
            # wallpaper. OpenRGB itself ships with the 127.0.0.1
            # default for the same reason. Users on LAN-aware setups
            # (driving from another machine) can flip this back to
            # 0.0.0.0 or a specific NIC address explicitly.
            "host":     "127.0.0.1",
            "port":     6743,
            # Grid dimensions per screen for the virtual device's
            # matrix_map. Defaults to a reasonable 32×16 (matches the
            # SignalRGB plugin's typical grid resolution). Per-screen
            # override keyed by screen index. The bridge wires the
            # matrix's row-major LED indices to the wallpaper's grid
            # zones on update.
            "matrix":   {str(n): [32, 16] for n in range(N_SCREENS)},
        },
        "openrgbOutput": {
            "enabled":      False,
            "host":         "127.0.0.1",
            "port":         6742,
            "sourceScreen": 0,
            # v1.5.0-beta hotfix6 / spatial-mapping: per-device
            # normalised (x, y) position on the source-screen's
            # colour grid. Default is the centre (0.5, 0.5), which
            # matches the v1.4 "averaged colour" behaviour on
            # uniform effects. User drags each device's marker on
            # a live-preview canvas in the Configurator to tell
            # the bridge where in the wallpaper to sample the
            # device's colour from. Keyed by stringified OpenRGB
            # device id (the index assigned by the SDK enum).
            "deviceMapping": {},
        },
        # v1.5.0-beta: per-screen colour-source picker. Default keeps
        # every screen on the historical SignalRGB UDP path so existing
        # installs keep working unchanged. Other recognised types:
        #   "openrgb"  → poll an OpenRGB device's current LEDs at 30 Hz
        #   "sacn"     → subscribe to an E1.31 multicast universe
        # The SourceManager validates incoming frames against this map;
        # frames from the wrong source for a given screen are dropped.
        "sources": {
            str(n): {"type": "signalrgb"} for n in range(N_SCREENS)
        },
        # v1.5.0-beta: sACN/E1.31 outbound emitter — parallel to the
        # OpenRGB-output channel above, hooks the broadcaster's frame
        # tap. When enabled, broadcasts the per-screen averaged glow
        # to one configured universe per screen on the standard E1.31
        # multicast group (239.255.X.Y, port 5568). Receivers: xLights,
        # QLC+, Hyperion, any hardware ArtNet/sACN node, etc.
        "sacnOutput": {
            "enabled":   False,
            # "multicast" (default, conformant) or "unicast" (point at
            # a specific receiver — useful when traversing a router
            # that drops 239.255/16 traffic).
            "destination": "multicast",
            "unicastHost": "",
            "priority":  100,
            # Per-screen universe assignment. screen index → universe.
            # Defaults: screen 0 → universe 1, screen 1 → 2, …
            "universes": {str(n): n + 1 for n in range(N_SCREENS)},
        },
        # v1.5.0-beta: REST API bearer token. Auto-generated on first
        # run; shown + regenerable in the Configurator's System card.
        # Bypassed for loopback requests so the existing Configurator
        # / wallpaper page keep working without changes — gating only
        # kicks in when a request arrives over a non-127.0.0.1 socket
        # (future-proofing for the LAN-binding opt-in).
        "apiToken": secrets.token_urlsafe(32),
        # v1.5.0-beta: HA / MQTT bridge config. Disabled by default;
        # publishes per-screen state to a configurable topic prefix
        # and subscribes to .../set topics for control. See the
        # MqttBridge class for the topic layout.
        "mqttBridge": {
            "enabled":     False,
            "host":        "localhost",
            "port":        1883,
            "username":    "",
            "password":    "",
            "clientId":    "signalrgb-wallpaper",
            "topicPrefix": "signalrgb-wallpaper",
            # HA MQTT Discovery: bridge publishes `<discoveryPrefix>
            # /<component>/<bridge>/<entity>/config` payloads on
            # connect so Home Assistant auto-creates entities under
            # one device card. Default "homeassistant" matches
            # HA's out-of-the-box discovery topic. Set blank to
            # suppress discovery entirely (raw topics still publish).
            "discoveryPrefix": "homeassistant",
        },
        "screens": {str(n): dict(DEFAULT_SCREEN_SETTINGS) for n in range(N_SCREENS)},
    }


def _migrate_config(cfg: dict) -> dict:
    """Apply structural migrations to a loaded config.json before the
    generic `setdefault` backfill runs in load_config(). One branch per
    `from_version → to_version`; each branch should be idempotent so
    re-running on an already-migrated config is a no-op.

    v1.2.13 — initial scaffold. Empty for now (every shape change so
    far has been additive enough that the `setdefault` backfill +
    DEFAULT_SCREEN_SETTINGS merge in load_config() covered it). Add a
    branch the next time a key gets renamed or its inner shape
    changes — bump CONFIG_VERSION at the same time."""
    try:
        cur = int(cfg.get("version") or 0)
    except (TypeError, ValueError):
        cur = 0
    if cur >= CONFIG_VERSION:
        return cfg
    # Stamp the running version so a subsequent save_config records
    # the migrated state. Branches below would update `cur` as they
    # apply each step.
    cfg["version"] = CONFIG_VERSION
    return cfg


def load_config() -> dict:
    p = config_path()
    if not p.exists():
        cfg = default_config()
        save_config(cfg)
        return cfg
    try:
        with p.open("r", encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception as e:
        print(f"[config] load failed ({e}); resetting to defaults")
        cfg = default_config()
        save_config(cfg)
        return cfg
    # v1.2.13: run targeted migrations BEFORE the generic setdefault
    # backfill below. Backfill assumes shape; migrations fix shape.
    cfg = _migrate_config(cfg)
    # Migrate / backfill so older configs gain new fields without erroring.
    cfg.setdefault("version", CONFIG_VERSION)
    cfg.setdefault("screenCount", 1)
    try:
        cfg["screenCount"] = max(1, min(N_SCREENS, int(cfg["screenCount"])))
    except (TypeError, ValueError):
        cfg["screenCount"] = 1
    cfg.setdefault("fullscreenPause", True)
    cfg["fullscreenPause"] = bool(cfg.get("fullscreenPause", True))
    cfg.setdefault("updateCheckEnabled", True)
    cfg["updateCheckEnabled"] = bool(cfg.get("updateCheckEnabled", True))
    cfg.setdefault("allowBetas", False)
    cfg["allowBetas"] = bool(cfg.get("allowBetas", False))
    cfg.setdefault("language", "auto")
    if cfg.get("language") not in ("auto", "en", "de"):
        cfg["language"] = "auto"
    # v1.4.0-beta: OpenRGB output config block. Backfill the whole
    # sub-dict for pre-v1.4 configs; setdefault each leaf inside it so
    # a partial override (user manually edited just `enabled`) keeps
    # the other defaults.
    cfg.setdefault("openrgbOutput", {})
    if not isinstance(cfg.get("openrgbOutput"), dict):
        cfg["openrgbOutput"] = {}
    cfg["openrgbOutput"].setdefault("enabled", False)
    cfg["openrgbOutput"].setdefault("host", "127.0.0.1")
    cfg["openrgbOutput"].setdefault("port", 6742)
    cfg["openrgbOutput"].setdefault("sourceScreen", 0)
    # v1.5.0-beta spatial-mapping backfill. Shape: {id_str: {x, y}}.
    cfg["openrgbOutput"].setdefault("deviceMapping", {})
    if not isinstance(cfg["openrgbOutput"].get("deviceMapping"), dict):
        cfg["openrgbOutput"]["deviceMapping"] = {}
    # v1.6.2-beta: OpenRGB-SDK server block. Backfill for pre-v1.6.2
    # configs. Sources list adds "openrgb-sdk" as a valid `type` in
    # the per-screen picker so the wallpaper can be told to render
    # SDK-server-driven colours.
    cfg.setdefault("openrgbSdkServer", {})
    if not isinstance(cfg.get("openrgbSdkServer"), dict):
        cfg["openrgbSdkServer"] = {}
    cfg["openrgbSdkServer"].setdefault("enabled", False)
    # v1.6.4-beta: loopback default (was 0.0.0.0 = LAN-exposed).
    cfg["openrgbSdkServer"].setdefault("host", "127.0.0.1")
    cfg["openrgbSdkServer"].setdefault("port", 6743)
    cfg["openrgbSdkServer"].setdefault("matrix", {})
    if not isinstance(cfg["openrgbSdkServer"].get("matrix"), dict):
        cfg["openrgbSdkServer"]["matrix"] = {}
    for n in range(N_SCREENS):
        m = cfg["openrgbSdkServer"]["matrix"].setdefault(str(n), [32, 16])
        # Tolerate single-int (treated as square) or list/tuple.
        if isinstance(m, int):
            cfg["openrgbSdkServer"]["matrix"][str(n)] = [m, m]
        elif (not isinstance(m, (list, tuple)) or len(m) != 2
              or not all(isinstance(v, int) and v > 0 for v in m)):
            cfg["openrgbSdkServer"]["matrix"][str(n)] = [32, 16]
    # v1.5.0-beta: per-screen source picker. Default every screen to
    # "signalrgb" so existing installs see no behavioural change.
    cfg.setdefault("sources", {})
    if not isinstance(cfg.get("sources"), dict):
        cfg["sources"] = {}
    for n in range(N_SCREENS):
        src = cfg["sources"].setdefault(str(n), {})
        if not isinstance(src, dict):
            cfg["sources"][str(n)] = src = {}
        src.setdefault("type", "signalrgb")
        if src["type"] not in ("signalrgb", "openrgb", "sacn", "openrgb-sdk"):
            src["type"] = "signalrgb"
        # Per-type defaults — kept in the same dict so the Configurator
        # can read every field whether the source is currently active
        # or not (UI keeps last-used values when switching).
        if src["type"] == "openrgb":
            src.setdefault("host", "127.0.0.1")
            src.setdefault("port", 6742)
            src.setdefault("deviceIndex", 0)
        elif src["type"] == "sacn":
            src.setdefault("universe", n + 1)
    # v1.5.0-beta: sACN output block. Same shape-tolerant backfill as
    # openrgbOutput above.
    cfg.setdefault("sacnOutput", {})
    if not isinstance(cfg.get("sacnOutput"), dict):
        cfg["sacnOutput"] = {}
    cfg["sacnOutput"].setdefault("enabled", False)
    cfg["sacnOutput"].setdefault("destination", "multicast")
    cfg["sacnOutput"].setdefault("unicastHost", "")
    cfg["sacnOutput"].setdefault("priority", 100)
    cfg["sacnOutput"].setdefault("universes", {})
    if not isinstance(cfg["sacnOutput"]["universes"], dict):
        cfg["sacnOutput"]["universes"] = {}
    for n in range(N_SCREENS):
        cfg["sacnOutput"]["universes"].setdefault(str(n), n + 1)
    # v1.5.0-beta: REST API token backfill. Generated lazily so
    # pre-v1.5 configs get a fresh token on first migration; existing
    # tokens (string, non-empty) are preserved across upgrades.
    tok = cfg.get("apiToken")
    if not (isinstance(tok, str) and len(tok) >= 16):
        cfg["apiToken"] = secrets.token_urlsafe(32)
    # v1.5.0-beta: MQTT bridge backfill.
    cfg.setdefault("mqttBridge", {})
    if not isinstance(cfg.get("mqttBridge"), dict):
        cfg["mqttBridge"] = {}
    cfg["mqttBridge"].setdefault("enabled", False)
    cfg["mqttBridge"].setdefault("host", "localhost")
    cfg["mqttBridge"].setdefault("port", 1883)
    cfg["mqttBridge"].setdefault("username", "")
    cfg["mqttBridge"].setdefault("password", "")
    cfg["mqttBridge"].setdefault("clientId", "signalrgb-wallpaper")
    cfg["mqttBridge"].setdefault("topicPrefix", "signalrgb-wallpaper")
    cfg["mqttBridge"].setdefault("discoveryPrefix", "homeassistant")
    cfg.setdefault("screens", {})
    for n in range(N_SCREENS):
        s = cfg["screens"].setdefault(str(n), {})
        for k, v in DEFAULT_SCREEN_SETTINGS.items():
            s.setdefault(k, v)
        # Pad / truncate the presets list to PRESET_SLOTS so a config
        # written by an older build (with no presets) gets the right
        # number of empty slots, and one from a future build with more
        # slots gets the surplus dropped (defensive, not critical).
        if not isinstance(s.get("presets"), list):
            s["presets"] = [None] * PRESET_SLOTS
        elif len(s["presets"]) < PRESET_SLOTS:
            s["presets"] = list(s["presets"]) + [None] * (PRESET_SLOTS - len(s["presets"]))
        elif len(s["presets"]) > PRESET_SLOTS:
            s["presets"] = list(s["presets"])[:PRESET_SLOTS]
        # v1.2.13: drop stale bgImage references whose file no longer
        # exists on disk. Pre-v1.2.13 a manual cleanup of the screens
        # folder left bgImage pointing into the void; the wallpaper
        # page would silently fail to load anything and the
        # Configurator's library overview rendered a broken thumbnail.
        bg = s.get("bgImage")
        if isinstance(bg, str) and bg:
            # Only check absolute paths — http(s)/data URLs pass
            # through. Network reachability isn't our problem.
            looks_local = not bg.startswith(("http://", "https://", "data:"))
            if looks_local:
                bg_path = bg.replace("file://", "").lstrip("/")
                # bridge stores paths the wallpaper-page-side proxy
                # consumes; treat absolute paths or screens-dir
                # relatives as resolvable here.
                try:
                    if not Path(bg).exists() and not (screens_dir() / bg_path).exists():
                        print(f"[config] dropping stale bgImage for screen {n}: {bg}")
                        s["bgImage"] = ""
                except Exception:
                    pass
    return cfg


def save_config(cfg: dict) -> None:
    p = config_path()
    tmp = p.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    tmp.replace(p)
