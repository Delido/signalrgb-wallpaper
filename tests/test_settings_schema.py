"""One entry per setting (app/schema.py, app/bridge_settings.py).

Before v2.8 defaults, whitelist, preset keys, look keys and the
"Apply to all screens" lists were kept by hand and drifted apart:
weatherReactiveAmbient had a default and a switch in the Configurator but
was missing from the whitelist, so the switch never did anything; and
"Apply to all screens" skipped the glow brightness, the theme and the
mouse effects because nobody had added them there.

What this suite guards:
  * the rules of the settings, stated once more as intent
  * no two screens share a list or dict
  * the Configurator's own fallbacks match the defaults
  * bridge-wide values are cleaned, refused and stored correctly

Run: python tests/test_settings_schema.py
"""

import copy
import json
import re
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO_ROOT, Results, app_module, emit  # noqa: E402

S = app_module("schema")
B = app_module("bridge_settings")
R = S.SCREEN_SETTINGS
CONF = "\n".join(p.read_text(encoding="utf-8") for p in
                 [REPO_ROOT / "wallpaper_bridge" / "configurator.html",
                  *sorted((REPO_ROOT / "wallpaper_bridge" / "ui").glob("configurator/*.js"))])


def rules(r):
    emit("\nrules")
    # Never written by a client, never in a preset, never mirrored.
    for k in ("viewportW", "viewportH", "presets", "lookUndo"):
        r.check(f"{k} is private to its screen",
                not (R[k].settable or R[k].preset or R[k].mirrored))
    r.check("the monitor layout is not mirrored", not R["monitorSetup"].mirrored)
    r.eq("machine choices are off limits for Quick Looks", S.BUNDLE_FORBIDDEN_KEYS,
         {"gridRenderer", "glassQuality", "frameRate"})
    r.check("machine choices are not in presets",
            not S.BUNDLE_FORBIDDEN_KEYS & set(S.PRESET_SNAPSHOT_KEYS))
    r.check("widget placement has its own path, not setting-update",
            not R["widgets"].settable and R["widgets"].preset)
    r.check("locks are not in presets", not R["widgetsLocked"].preset)
    r.check("what a look resets can also be set",
            set(S.QUICK_LOOK_VISUAL_KEYS) <= S.SETTABLE_SCREEN_KEYS)
    r.check("the weather switch reaches the config",
            R["weatherReactiveAmbient"].settable, "it never did before v2.8")

    emit("\nevery switch in the Configurator is accepted")
    sent = set(re.findall(r'setSetting\("(\w+)"', CONF))
    r.check("the controls were found", len(sent) > 15, str(len(sent)))
    r.eq("sent but not settable", sorted(sent - S.SETTABLE_SCREEN_KEYS), [])

    emit("\nApply to all screens")
    placed = {k for ks in S.SECTION_KEYS.values() for k in ks}
    own_path = {"mirrorOf", "cycle", "monitorSetup"}
    r.eq("settable keys that belong to no card",
         sorted(S.SETTABLE_SCREEN_KEYS - placed - own_path), [])
    r.eq("no section name is misspelt",
         {s.section for s in R.values()} - {""}, set(S.SECTION_KEYS))


def isolation(r):
    emit("\nno shared lists or dicts")
    cfg = app_module("config").default_config()
    cfg["screens"]["0"]["cycle"]["enabled"] = True
    cfg["screens"]["0"]["widgets"].append({"id": "x"})
    r.check("changing screen 1 leaves screen 2 alone",
            cfg["screens"]["1"]["cycle"]["enabled"] is False
            and cfg["screens"]["1"]["widgets"] == [])
    r.check("and leaves the defaults alone",
            S.DEFAULT_SCREEN_SETTINGS["cycle"]["enabled"] is False
            and S.DEFAULT_SCREEN_SETTINGS["widgets"] == [])


def fallbacks(r):
    emit("\nConfigurator fallbacks equal the defaults")
    seen = 0
    for key, lit in re.findall(
            r'settings\.(\w+)\s*(?:\?\?|\|\|)\s*("[^"]*"|[0-9.]+|true|false)', CONF):
        # The viewport fallback is a drawing size, not a setting.
        if key not in R or key.startswith("viewport"):
            continue
        seen += 1
        if json.loads(lit) != R[key].default:
            r.check(f"{key}", False, f"falls back to {lit}, default is {R[key].default!r}")
    r.check("all of them match", seen > 20, f"only {seen} found")


def bridge_wide(r):
    emit("\nbridge-wide settings")
    ops = app_module("settings_ops")
    saved, pushed = [], []
    ops.save_config = saved.append

    class Runtime(ops.SettingsOps):
        def __init__(self):
            self.config_lock = threading.RLock()
            self.config = app_module("config").default_config()
            self.broadcaster = None

        def _get_settings(self, n):
            return copy.deepcopy(self.config["screens"][str(n)])

        def push_settings(self, n, settings):
            pushed.append(n)

    def put(key, value):
        saved.clear(), pushed.clear()
        rt.update_bridge_setting(key, value)
        return rt.config.get(key)

    rt = Runtime()
    r.eq("screenCount is clamped", put("screenCount", 99), S.N_SCREENS)
    r.eq("and pushed to every screen", pushed, list(range(S.N_SCREENS)))
    r.eq("rubbish is refused", (put("screenCount", "many"), saved), (S.N_SCREENS, []))
    r.eq("the same value again is not saved", (put("screenCount", 4), saved), (4, []))
    r.eq("an unknown key is not stored", (put("nonsense", 1), saved), (None, []))

    out = put("openrgbOutput", {"enabled": 1, "port": 999999, "sourceScreen": 9, "deviceMapping": {
        "0": {"x": 2, "y": -1}, "1": {"mode": "line", "x": 0, "y": 0, "x2": 1, "y2": .5},
        "2": {"mode": "line", "x": 0, "y": 0, "x2": "?", "y2": 0}, "bad": {}, "3": 5}})
    r.eq("OpenRGB output is clamped", (out["enabled"], out["port"], out["sourceScreen"]), (True, 65535, 3))
    r.eq("device spots: clamped, line kept, broken line -> point, junk dropped",
         out["deviceMapping"], {"0": {"x": 1.0, "y": 0.0},
                                "1": {"x": 0.0, "y": 0.0, "x2": 1.0, "y2": 0.5, "mode": "line"},
                                "2": {"x": 0.0, "y": 0.0}})
    r.eq("not a dict is refused", (put("openrgbOutput", "x"), saved), (out, []))

    sdk = put("openrgbSdkServer", {"enabled": True, "matrix": {"0": [999, 8], "1": [0, 1], "2": "x"}})
    r.eq("SDK server matrix", [sdk["matrix"][k] for k in "0123"], [[256, 8], [32, 16], [32, 16], [32, 16]])
    r.eq("SDK server without an address stays on this machine", sdk["host"], "127.0.0.1")

    src = put("sources", {"0": {"type": "openrgb"}, "1": {"type": "sacn", "universe": 0},
                          "2": {"type": "??"}, "3": {"type": "openrgb", "port": "x"}})
    r.eq("sources", src, {"0": {"type": "openrgb", "host": "127.0.0.1", "port": 6742, "deviceIndex": 0},
                          "1": {"type": "sacn", "universe": 1}, "2": {"type": "signalrgb"},
                          "3": {"type": "signalrgb"}})
    dmx = put("sacnOutput", {"destination": "smoke", "priority": 500, "universes": {"0": 7}})
    r.eq("sACN output", (dmx["destination"], dmx["priority"], dmx["universes"]),
         ("multicast", 200, {"0": 7, "1": 2, "2": 3, "3": 4}))

    put("mqttBridge", {"password": "secret", "discoveryPrefix": ""})
    kept = put("mqttBridge", {"password": "***", "host": "h", "discoveryPrefix": ""})
    r.eq("the redacted MQTT password keeps the real one", kept["password"], "secret")
    r.eq("a blank discovery prefix stays blank", kept["discoveryPrefix"], "")

    ops.set_autostart = lambda on: False
    pushed.clear()
    rt.update_bridge_setting("autostart", True)
    r.eq("a failed autostart change is pushed back to the switch", pushed, list(range(S.N_SCREENS)))
    r.check("autostart never lands in config.json", "autostart" not in rt.config)

    r.eq("every setting of the default config has a rule",
         sorted(set(app_module("config").default_config()) - set(B.BRIDGE_SETTINGS)
                - {"version", "profiles", "apiToken", "screens"}), [])


def main():
    r = Results("settings schema")
    for part in (rules, isolation, fallbacks, bridge_wide):
        part(r)
    return 0 if r.summary() else 1


if __name__ == "__main__":
    sys.exit(main())
