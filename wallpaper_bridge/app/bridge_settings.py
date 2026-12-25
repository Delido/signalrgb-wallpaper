"""Bridge-wide settings: which exist and what a valid value looks like.

One entry in BRIDGE_SETTINGS per key. A cleaner turns whatever a client
sent into the value to store, or raises ValueError to refuse it, so a
malformed push can never reach config.json. What happens after storing
(rebind a port, start hotkeys ...) is SettingsOps._bridge_setting_effect.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .schema import N_SCREENS

SOURCE_TYPES = ("signalrgb", "openrgb", "sacn", "openrgb-sdk", "glimmer")


def _port(raw, default: int) -> int:
    return max(1, min(65535, int(raw or default)))


def _unit(raw) -> float:
    return round(max(0.0, min(1.0, float(raw))), 4)


def _need_dict(value) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"not a dict: {type(value).__name__}")
    return value


def _sub_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _bool(value, prev):
    return bool(value)


def _screen_count(value, prev):
    return max(1, min(N_SCREENS, int(value)))


def _choice(*allowed):
    def clean(value, prev):
        v = str(value or allowed[0]).lower()
        if v not in allowed:
            raise ValueError(f"{value!r} is not one of {allowed}")
        return v
    return clean


def _openrgb_output(value, prev):
    value = _need_dict(value)
    # Each device samples the glow at a normalised point (x, y), or along
    # a line to (x2, y2) when mode is "line". An unusable line falls back
    # to the point; an unusable device entry is dropped.
    mapping: dict[str, dict] = {}
    for dev, spot in _sub_dict(value.get("deviceMapping")).items():
        if not isinstance(spot, dict):
            continue
        try:
            dev_id = str(int(dev))
            entry: dict = {"x": _unit(spot.get("x", 0.5)), "y": _unit(spot.get("y", 0.5))}
        except (TypeError, ValueError):
            continue
        if spot.get("mode") == "line" and "x2" in spot and "y2" in spot:
            try:
                entry.update(x2=_unit(spot["x2"]), y2=_unit(spot["y2"]), mode="line")
            except (TypeError, ValueError):
                pass
        mapping[dev_id] = entry
    return {
        "enabled":       bool(value.get("enabled", False)),
        "host":          str(value.get("host") or "127.0.0.1")[:128],
        "port":          _port(value.get("port"), 6742),
        "sourceScreen":  max(0, min(N_SCREENS - 1, int(value.get("sourceScreen") or 0))),
        "deviceMapping": mapping,
    }


def _openrgb_sdk_server(value, prev):
    value = _need_dict(value)
    raw = _sub_dict(value.get("matrix"))
    matrix: dict[str, list[int]] = {}
    for n in range(N_SCREENS):
        m = raw.get(str(n))
        if not (isinstance(m, (list, tuple)) and len(m) == 2
                and all(isinstance(v, int) and v > 0 for v in m)):
            m = (32, 16)
        # The wire format's uint16 matrix size (4 bytes per cell) tops out
        # near 16k cells; 256 per side is a generous cap.
        matrix[str(n)] = [min(256, int(v)) for v in m]
    return {
        "enabled": bool(value.get("enabled", False)),
        # Loopback unless the user names an address: 0.0.0.0 would let
        # the whole LAN drive the wallpaper.
        "host":    str(value.get("host") or "127.0.0.1")[:128],
        "port":    _port(value.get("port"), 6743),
        "matrix":  matrix,
    }


def _sources(value, prev):
    value = _need_dict(value)
    out: dict[str, dict] = {}
    for n in range(N_SCREENS):
        raw = _sub_dict(value.get(str(n)) or value.get(n))
        kind = raw.get("type")
        entry = {"type": kind if kind in SOURCE_TYPES else "signalrgb"}
        if kind == "openrgb":
            try:
                entry.update(host=str(raw.get("host") or "127.0.0.1")[:128],
                             port=_port(raw.get("port"), 6742),
                             deviceIndex=max(0, int(raw.get("deviceIndex") or 0)))
            except (TypeError, ValueError):
                entry = {"type": "signalrgb"}
        elif kind == "sacn":
            entry["universe"] = _universe(raw.get("universe"), 1)
        # glimmer has nothing to set either.
        # openrgb-sdk has nothing per screen; the server is configured
        # once, under openrgbSdkServer.
        out[str(n)] = entry
    return out


def _universe(raw, default: int) -> int:
    try:
        u = int(raw or default)
    except (TypeError, ValueError):
        u = default
    return max(1, min(63999, u))


def _sacn_output(value, prev):
    value = _need_dict(value)
    dest = str(value.get("destination") or "multicast")
    raw = _sub_dict(value.get("universes"))
    return {
        "enabled":     bool(value.get("enabled", False)),
        "destination": dest if dest in ("multicast", "unicast") else "multicast",
        "unicastHost": str(value.get("unicastHost") or "")[:128],
        "priority":    max(0, min(200, int(value.get("priority") or 100))),
        "universes":   {str(n): _universe(raw.get(str(n)) or raw.get(n), n + 1)
                        for n in range(N_SCREENS)},
    }


def _mqtt_bridge(value, prev):
    value = _need_dict(value)
    # The Configurator only ever sees "***". Getting that back, or nothing,
    # means the password was not touched.
    password = str(value.get("password") or "")
    if password in ("***", ""):
        password = str(_sub_dict(prev).get("password") or "")
    discovery = value.get("discoveryPrefix")
    return {
        "enabled":         bool(value.get("enabled", False)),
        "host":            str(value.get("host") or "localhost")[:128],
        "port":            _port(value.get("port"), 1883),
        "username":        str(value.get("username") or "")[:128],
        "password":        password[:256],
        "clientId":        str(value.get("clientId") or "signalrgb-wallpaper")[:64],
        "topicPrefix":     str(value.get("topicPrefix") or "signalrgb-wallpaper")[:64],
        # Blank is valid here: it switches discovery off.
        "discoveryPrefix": str("homeassistant" if discovery is None else discovery)[:64],
    }


@dataclass(frozen=True)
class BridgeSetting:
    clean: Callable            # (value, previous stored value) -> value to store
    default: object = None     # what a missing key means
    # Send every page its settings again afterwards, because the message
    # carries this value.
    push: bool = False


BRIDGE_SETTINGS = {
    "screenCount":          BridgeSetting(_screen_count, push=True),
    "language":             BridgeSetting(_choice("auto", "en", "de"), push=True),
    "glowCoalesce":         BridgeSetting(_bool, True, push=True),
    "signalrgbSensorMode":  BridgeSetting(_choice("single", "full"), "single", push=True),
    "presetHotkeysEnabled": BridgeSetting(_bool, False),
    # Read by their consumers on the next poll.
    "fullscreenPause":      BridgeSetting(_bool, True),
    "updateCheckEnabled":   BridgeSetting(_bool, True),
    "allowBetas":           BridgeSetting(_bool, False),
    # Which version's "What's new" was dismissed.
    "lastSeenAppVersion":   BridgeSetting(lambda v, prev: str(v or "").strip(), ""),
    "openrgbOutput":        BridgeSetting(_openrgb_output),
    "openrgbSdkServer":     BridgeSetting(_openrgb_sdk_server),
    "sources":              BridgeSetting(_sources),
    "sacnOutput":           BridgeSetting(_sacn_output),
    "mqttBridge":           BridgeSetting(_mqtt_bridge),
}
