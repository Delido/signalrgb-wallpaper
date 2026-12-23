"""MQTT bridge."""

from __future__ import annotations

import json
import threading
import time

from .schema import PRESET_SLOTS
from .version import APP_VERSION


# v1.5.0-beta: MQTT 3.1.1 client for the HA / MQTT bridge.
try:
    from mqtt_client import MQTTClient as _MQTTClient
except Exception as _e:
    _MQTTClient = None
    print(f"[mqtt] client module load failed: {_e}")


def _redact_mqtt(d: dict) -> dict:
    """Copy of the mqttBridge config with `password` blanked. Used
    by Configurator pushes so a screenshot doesn't leak the broker
    credential; the real value stays only on disk + in the worker
    thread's `_connect` path."""
    out = dict(d or {})
    if out.get("password"):
        out["password"] = "***"
    return out


# ============================================================================
# MQTT bridge — publish wallpaper state, subscribe to control topics (v1.5)
# ============================================================================

class MqttBridge:
    """v1.5.0-beta: MQTT bridge for Home Assistant + scripts.

    Publishes per-screen state (active preset, manual-pause flag,
    glow colour, current background) under a configurable topic
    prefix, and subscribes to `*/set` topics for control. Designed
    around HA's MQTT-Discovery conventions so adding the bridge as
    an integration is a one-line broker config.

    Topic layout (with the default `signalrgb-wallpaper` prefix):

        signalrgb-wallpaper/bridge/online        retained "online"/"offline"
        signalrgb-wallpaper/bridge/version       retained, app version
        signalrgb-wallpaper/screen/<n>/preset    retained, active slot (or "-")
        signalrgb-wallpaper/screen/<n>/preset/set            apply preset slot
        signalrgb-wallpaper/screen/<n>/pause     retained, "on"/"off"
        signalrgb-wallpaper/screen/<n>/pause/set             "on" / "off"
        signalrgb-wallpaper/screen/<n>/background retained, current bg path
        signalrgb-wallpaper/screen/<n>/glow      retained, "#rrggbb"

    State publishes throttle to once per change — we listen on the
    broadcaster's frame tap for glow updates + push on settings
    push for everything else. The publisher worker thread does the
    keep-alive + reconnect-with-backoff dance."""

    PUBLISH_INTERVAL_S = 1.0      # max state-refresh rate
    RECONNECT_MIN_S    = 2.0
    RECONNECT_MAX_S    = 60.0

    def __init__(self, bridge_runtime):
        self.bridge = bridge_runtime
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._client = None
        self._last_error: str = ""
        self._last_connect_ts: float = 0.0
        # Per-screen latest colour cache, populated by the frame tap.
        self._latest_color: dict[int, tuple] = {}
        # Per-screen last-published cache so we only re-publish on change.
        self._published: dict[str, str] = {}
        # Status counters surfaced to /api/v1/mqtt/status.
        self._publish_count = 0
        self._recv_count = 0

    def start(self) -> None:
        if _MQTTClient is None:
            print("[mqtt] client module unavailable — bridge disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="mqtt-bridge")
        self._thread.start()
        print("[mqtt] bridge manager started (will connect on demand)")

    def stop(self) -> None:
        self._stop.set()

    def on_frame(self, screen: int, payload: bytes) -> None:
        """Frame-tap entry point. Averages once + caches; the worker
        publishes the colour on its tick if it changed. Quietly
        skipped when disabled."""
        if not self._is_enabled():
            return
        if len(payload) < 7:
            return
        w = (payload[3] << 8) | payload[4]
        h = (payload[5] << 8) | payload[6]
        total = w * h
        if total <= 0:
            return
        data = payload[7:]
        if len(data) < total * 3:
            return
        r_sum = g_sum = b_sum = 0
        off = 0
        for _ in range(total):
            r_sum += data[off]
            g_sum += data[off + 1]
            b_sum += data[off + 2]
            off += 3
        self._latest_color[screen] = (
            r_sum // total, g_sum // total, b_sum // total)

    def get_status(self) -> dict:
        return {
            "available":     _MQTTClient is not None,
            "enabled":       self._is_enabled(),
            "connected":     bool(self._client and self._client.is_connected),
            "lastError":     self._last_error,
            "lastConnectTs": self._last_connect_ts,
            "publishCount":  self._publish_count,
            "recvCount":     self._recv_count,
            "topicPrefix":   self._cfg().get("topicPrefix", ""),
            "host":          self._cfg().get("host", ""),
        }

    # ── config helpers ─────────────────────────────────────────────────

    def _cfg(self) -> dict:
        try:
            with self.bridge.config_lock:
                return dict(self.bridge.config.get("mqttBridge") or {})
        except Exception:
            return {}

    def _is_enabled(self) -> bool:
        return bool(self._cfg().get("enabled", False))

    def _prefix(self) -> str:
        return str(self._cfg().get("topicPrefix") or "signalrgb-wallpaper")

    # ── publish helpers ────────────────────────────────────────────────

    def _publish_retained(self, suffix: str, payload: str) -> None:
        if not (self._client and self._client.is_connected):
            return
        topic = self._prefix() + "/" + suffix
        if self._published.get(topic) == payload:
            return
        if self._client.publish(topic, payload, retain=True):
            self._published[topic] = payload
            self._publish_count += 1

    def _publish_state_snapshot(self) -> None:
        """One pass of per-screen state publishes. Pulls from the
        bridge's config + the latest frame-tap colour cache."""
        try:
            with self.bridge.config_lock:
                screens_cfg = dict(self.bridge.config.get("screens") or {})
                screen_count = int(self.bridge.config.get("screenCount") or 1)
        except Exception:
            return
        for n in range(screen_count):
            s = screens_cfg.get(str(n)) or {}
            bg = str(s.get("bgImage") or "")
            self._publish_retained(f"screen/{n}/background", bg)
            # Active preset slot — we track this by comparing the
            # current full settings hash to each preset hash. Cheap
            # for the typical 4-slot case.
            active = "-"
            for slot_idx, preset in enumerate(s.get("presets") or []):
                if preset is None:
                    continue
                # Comparing the saved preset shape against `s` is a
                # superset check: we treat the slot as active when
                # bgImage matches (proxy for "this preset is on").
                if preset.get("bgImage") == bg and bg:
                    active = str(slot_idx)
                    break
            self._publish_retained(f"screen/{n}/preset", active)
            colour = self._latest_color.get(n)
            if colour is not None:
                hex_ = f"#{colour[0]:02x}{colour[1]:02x}{colour[2]:02x}"
                self._publish_retained(f"screen/{n}/glow", hex_)
        # Pause state is bridge-global today (manual + fullscreen).
        try:
            paused = self.bridge.is_manual_paused()
        except Exception:
            paused = False
        for n in range(screen_count):
            self._publish_retained(f"screen/{n}/pause",
                                    "on" if paused else "off")

    # ── subscribe callbacks ────────────────────────────────────────────

    def _on_preset_set(self, topic: str, payload: bytes) -> None:
        self._recv_count += 1
        # Topic: <prefix>/screen/<n>/preset/set
        parts = topic.split("/")
        try:
            n = int(parts[parts.index("screen") + 1])
            slot = int(payload.decode("utf-8", "replace").strip())
        except (ValueError, IndexError):
            return
        try:
            self.bridge.apply_preset(n, slot)
        except Exception as e:
            print(f"[mqtt] apply_preset failed: {e}")

    def _on_pause_set(self, topic: str, payload: bytes) -> None:
        self._recv_count += 1
        body = payload.decode("utf-8", "replace").strip().lower()
        paused = body in ("on", "true", "1", "pause", "paused")
        try:
            self.bridge.set_manual_pause(paused)
        except Exception as e:
            print(f"[mqtt] set_manual_pause failed: {e}")

    # ── worker loop ────────────────────────────────────────────────────

    def _disconnect_client(self) -> None:
        if self._client is not None:
            try: self._client.disconnect()
            except Exception: pass
            self._client = None
        self._published.clear()

    def _connect(self) -> bool:
        cfg = self._cfg()
        host       = str(cfg.get("host") or "localhost")
        port       = int(cfg.get("port") or 1883)
        username   = str(cfg.get("username") or "")
        password   = str(cfg.get("password") or "")
        client_id  = str(cfg.get("clientId") or "signalrgb-wallpaper")
        prefix     = str(cfg.get("topicPrefix") or "signalrgb-wallpaper")
        will_topic = prefix + "/bridge/online"
        c = _MQTTClient(host=host, port=port, client_id=client_id,
                         username=username, password=password,
                         will_topic=will_topic,
                         will_payload=b"offline",
                         will_retain=True)
        if not c.connect():
            self._last_error = c.last_error or "connect failed"
            return False
        # Online + version announcements (retained).
        c.publish(will_topic, "online", retain=True)
        c.publish(prefix + "/bridge/version", APP_VERSION, retain=True)
        # Subscribe to control surface.
        c.subscribe(prefix + "/screen/+/preset/set", self._on_preset_set)
        c.subscribe(prefix + "/screen/+/pause/set", self._on_pause_set)
        self._client = c
        self._last_error = ""
        self._last_connect_ts = time.time()
        print(f"[mqtt] connected to {host}:{port} as {client_id}")
        # v1.5.0-beta HA Discovery: publish entity-config payloads so
        # Home Assistant auto-creates one device with N×4 entities
        # (preset select, pause switch, glow + background sensors).
        # Re-published on every reconnect — retained, so HA picks
        # them up even if it boots after the bridge.
        try:
            self._publish_discovery(c, cfg, prefix, client_id)
        except Exception as e:
            print(f"[mqtt] discovery publish failed: {e}")
        return True

    def _publish_discovery(self, client, cfg: dict,
                            prefix: str, client_id: str) -> None:
        """Publish HA MQTT-Discovery config payloads. Blank
        discoveryPrefix suppresses (some users prefer manual YAML
        configuration of sensors)."""
        discovery_prefix = str(cfg.get("discoveryPrefix") or "")
        if not discovery_prefix:
            print("[mqtt] discoveryPrefix blank — skipping HA discovery")
            return
        try:
            with self.bridge.config_lock:
                screen_count = int(self.bridge.config.get("screenCount") or 1)
        except Exception:
            screen_count = 1
        # One device card in HA groups every screen's entities.
        # `identifiers` is what makes HA recognise repeat configs as
        # the same device on reconnect.
        device = {
            "identifiers":  [client_id],
            "name":         "SignalRGB Wallpaper Bridge",
            "manufacturer": "Delido",
            "model":        "Bridge",
            "sw_version":   APP_VERSION,
        }
        availability = {
            "availability_topic":    prefix + "/bridge/online",
            "payload_available":     "online",
            "payload_not_available": "offline",
        }
        # Per-screen entities. HA reads everything under one device.
        for n in range(screen_count):
            base_uid = f"{client_id}_screen{n}"
            # Preset select — slot 0..N-1 + "-" placeholder for "no preset".
            preset_cfg = {
                "name":          f"Screen {n + 1} Preset",
                "unique_id":     f"{base_uid}_preset",
                "object_id":     f"{base_uid}_preset",
                "state_topic":   f"{prefix}/screen/{n}/preset",
                "command_topic": f"{prefix}/screen/{n}/preset/set",
                "options":       ["-"] + [str(i) for i in range(PRESET_SLOTS)],
                "icon":          "mdi:format-list-numbered",
                "device":        device,
                **availability,
            }
            client.publish(
                f"{discovery_prefix}/select/{client_id}/screen{n}_preset/config",
                json.dumps(preset_cfg), retain=True)
            # Pause switch.
            pause_cfg = {
                "name":          f"Screen {n + 1} Pause",
                "unique_id":     f"{base_uid}_pause",
                "object_id":     f"{base_uid}_pause",
                "state_topic":   f"{prefix}/screen/{n}/pause",
                "command_topic": f"{prefix}/screen/{n}/pause/set",
                "payload_on":    "on",
                "payload_off":   "off",
                "icon":          "mdi:pause",
                "device":        device,
                **availability,
            }
            client.publish(
                f"{discovery_prefix}/switch/{client_id}/screen{n}_pause/config",
                json.dumps(pause_cfg), retain=True)
            # Glow colour sensor (#rrggbb hex string).
            glow_cfg = {
                "name":        f"Screen {n + 1} Glow",
                "unique_id":   f"{base_uid}_glow",
                "object_id":   f"{base_uid}_glow",
                "state_topic": f"{prefix}/screen/{n}/glow",
                "icon":        "mdi:palette",
                "device":      device,
                **availability,
            }
            client.publish(
                f"{discovery_prefix}/sensor/{client_id}/screen{n}_glow/config",
                json.dumps(glow_cfg), retain=True)
            # Background path sensor.
            bg_cfg = {
                "name":        f"Screen {n + 1} Background",
                "unique_id":   f"{base_uid}_bg",
                "object_id":   f"{base_uid}_bg",
                "state_topic": f"{prefix}/screen/{n}/background",
                "icon":        "mdi:image",
                "device":      device,
                **availability,
            }
            client.publish(
                f"{discovery_prefix}/sensor/{client_id}/screen{n}_background/config",
                json.dumps(bg_cfg), retain=True)
        print(f"[mqtt] published HA discovery for {screen_count} screen(s) "
              f"under {discovery_prefix}/.../{client_id}/")

    def _run(self) -> None:
        backoff = self.RECONNECT_MIN_S
        while not self._stop.is_set():
            if not self._is_enabled():
                self._disconnect_client()
                if self._stop.wait(1.0):
                    return
                backoff = self.RECONNECT_MIN_S
                continue
            if not (self._client and self._client.is_connected):
                self._disconnect_client()
                if not self._connect():
                    if self._stop.wait(backoff):
                        return
                    backoff = min(self.RECONNECT_MAX_S, backoff * 1.5)
                    continue
                backoff = self.RECONNECT_MIN_S
            try:
                self._publish_state_snapshot()
            except Exception as e:
                self._last_error = f"publish loop: {e}"
            if self._stop.wait(self.PUBLISH_INTERVAL_S):
                return
