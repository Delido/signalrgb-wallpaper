"""Glimmer as a colour and sensor source, and two false "all is well"
readings: the bridge taking itself for SignalRGB, and a frame rate that
stayed on its last value after the sender stopped.
"""
import http.server
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import Results, emit, load_bridge  # noqa: E402

b = load_bridge()
from app import signalrgb_sensors as SS  # noqa: E402
from app.glimmer import GlimmerPoller, parse_status  # noqa: E402
from app.sources import UdpReceiver  # noqa: E402

R = Results("glimmer")

emit("\nSignalRGB's own process")
for name, want in [("SignalRgb.exe", True), ("SignalRgbLauncher.exe", True),
                   ("SignalRGBBridge.exe", False), ("SignalRgbService.exe", False),
                   ("SignalRGBWallpaperSetup-2.8.1.exe", False), ("chrome.exe", False),
                   (None, False)]:
    R.eq(str(name), SS._is_signalrgb_process(name), want)

emit("\nmeasured frame rate")


class Loop:
    t = 100.0
    def time(self): return self.t


loop = Loop()
rx = UdpReceiver(None, None, loop)
R.eq("nothing received yet", rx.get_measured_fps(0), 0.0)
for _ in range(45):
    rx._bump_fps(0); loop.t += 0.05
R.check("20 frames/s are measured", 18 <= rx.get_measured_fps(0) <= 21, str(rx.get_measured_fps(0)))
loop.t += 4
R.eq("sender gone -> 0", rx.get_measured_fps(0), 0.0)
rx._bump_fps(0)
R.eq("the old rate does not come back with the first frame", rx.get_measured_fps(0), 0.0)
low = []
for _ in range(20):                     # unchanged picture: once a second
    loop.t += 0.98; rx._bump_fps(0); low.append(rx.get_measured_fps(0))
    loop.t += 0.5; low.append(rx.get_measured_fps(0)); loop.t -= 0.5
R.check("one frame a second never reads as gone", min(low[4:]) > 0, str(low))

emit("\nstatus format")
GOOD = {"app": "glimmer", "api": 1, "version": "1.0.0", "new": {"x": 1},
        "wallpaper": {"status": "on", "screens": 2},
        "sensors": [{"id": "gpuTemp", "name": "GPU Temperature", "value": 52.1, "unit": "°C"},
                    {"id": "coolant", "name": "Coolant Temperature", "value": 43, "unit": "°C"},
                    {"id": "pump", "name": "Pump", "value": 2790, "unit": "RPM"},
                    {"name": "bad", "value": "x"}, {"name": "nan", "value": float("nan")},
                    {"name": "flag", "value": True}, {"value": 1}, None]}
info = parse_status(GOOD)
R.eq("one sensor entry", info["sensors"]["Glimmer / GPU Temperature"],
     {"value": 52.1, "raw": "52.1 °C", "unit": "°C", "source": "glimmer"})
R.eq("broken entries are skipped", len(info["sensors"]), 3)
for label, d in [("another app", {**GOOD, "app": "x"}), ("another API", {**GOOD, "api": 2}),
                 ("a list", []), ("null", None)]:
    R.eq(f"{label} is not Glimmer", parse_status(d), None)
R.eq("missing parts are tolerated", parse_status({"app": "glimmer", "api": 1, "wallpaper": 3, "sensors": {}}),
     {"version": "", "status": "", "sensors": {}})

emit("\nautomatic sensors")
snap = dict(info["sensors"])
snap["A PC / GPU / GPU Temperature"] = {"value": 1, "unit": "°C"}
R.eq("GPU temperature: before LibreHardwareMonitor",
     SS._resolve_auto_sensor("gpu-temp", snap), "Glimmer / GPU Temperature")
R.eq("water", SS._resolve_auto_sensor("liquid-temp", snap), "Glimmer / Coolant Temperature")
R.eq("pump", SS._resolve_auto_sensor("pump", snap), "Glimmer / Pump")
snap["SignalRGB / GPU / GPU Temperature"] = {"value": 1, "unit": "°C"}
R.eq("SignalRGB stays first", SS._resolve_auto_sensor("gpu-temp", snap), "SignalRGB / GPU / GPU Temperature")

emit("\na source of its own")


class Bridge:
    config = {"sources": {"0": {"type": "signalrgb"}, "1": {"type": "glimmer"}}}
    glimmer = GlimmerPoller()


from app.bridge_settings import _sources  # noqa: E402
from app.sources import SourceManager  # noqa: E402

R.eq("the setting is stored", _sources({"1": {"type": "glimmer"}}, None)["1"], {"type": "glimmer"})
mgr, sent = SourceManager(Bridge, None), []
real_emit = mgr.emit
mgr.emit = lambda s, p, src: sent.append(s) if mgr.configured_source(s) == src else None


def shown():
    sent.clear(); mgr.emit_udp(0, b""); mgr.emit_udp(1, b"")
    return list(sent)


R.eq("Glimmer unknown: only the SignalRGB screen", shown(), [0])
R.check("...and it is looked for at once", Bridge.glimmer._wake.is_set())
Bridge.glimmer._info = {**info, "status": "blocked"}
R.eq("Glimmer stepped back for SignalRGB: same", shown(), [0])
Bridge.glimmer._info = info
R.eq("Glimmer sends: both", shown(), [0, 1])
Bridge.config = {"sources": {"0": {"type": "sacn"}, "1": {"type": "openrgb"}}}
R.eq("screens on another source stay untouched", shown(), [])

emit("\npoller")
reply = {"code": 200, "body": json.dumps(GOOD).encode()}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        reply["path"], reply["host"] = self.path, self.headers["Host"]
        self.send_response(reply["code"]); self.end_headers(); self.wfile.write(reply["body"])
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
p = GlimmerPoller(port=port)
R.eq("running: asked every 5 s without a sensor widget", p.poll(), p.IDLE_S)
R.eq("every second with one", GlimmerPoller(lambda: True, port).poll(), 1.0)
R.eq("address", (reply["path"], reply["host"]), ("/api/v1/status", f"127.0.0.1:{port}"))
st = p.get_status()
R.check("status", st["running"] and st["status"] == "on" and st["version"] == "1.0.0", str(st))
src = b.SensorSources(None, None, p)
R.check("joins the common sensor list", "Glimmer / Pump" in src.get_snapshot()
        and src.get_status()["online"] and src.get_status()["sensorCount"] == 3)
for label, code, body in [("HTTP 500", 500, b""), ("not JSON", 200, b"<html>"),
                          ("too large", 200, b" " * (p.MAX_BYTES + 5))]:
    reply.update(code=code, body=body)
    R.eq(f"{label}: not accepted", p._fetch(), None)
p.poll(); p.poll()
R.check("two misses are tolerated", p.get_status()["running"])
R.eq("after the third it is gone, and asked rarely", (p.poll(), p.get_status()["running"], p.get_snapshot()),
     (p.ABSENT_S, False, {}))
srv.shutdown(); srv.server_close()
R.eq("nothing listening", (p.poll(), p.get_status()["running"]), (p.ABSENT_S, False))

emit("")
sys.exit(0 if R.summary() else 1)
