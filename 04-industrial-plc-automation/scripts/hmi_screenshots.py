"""Drive the web HMI with a real browser against the live PLC and capture the operator screens.

Operator actions are real clicks on the HMI page (scripts/hmi_screens.mjs, Playwright + Chromium); the HMI
server turns them into Modbus writes to the OpenPLC runtime, which drives the simulated plant through the
remote I/O station. Plant faults are injected through a test-only control endpoint served here on
127.0.0.1:8081 (it is not part of the HMI). Output: results/hmi/*.png and results/hmi/hmi_session.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hmi.server import serve  # noqa: E402
from sim.process import PlantParams  # noqa: E402
from tools.rig import Rig  # noqa: E402

OUT = ROOT / "results" / "hmi"
HMI_PORT, CTRL_PORT = 8080, 8081


def control_server(rig: Rig, log: list) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            op = self.path.strip("/")
            reply = {}
            if op == "inject":
                rig.station.inject(req["fault"], req.get("arg", True))
            elif op == "clear":
                rig.station.clear(req.get("fault"))
            elif op == "link":
                rig.station.set_link(bool(req["up"]))
            elif op == "kill":
                rig.kill_runtime()
            elif op == "wait":
                key, ge = req["key"], float(req["ge"])
                reply["t"] = rig.wait_for(lambda s: s[key] >= ge, float(req.get("timeout", 30)))
            elif op == "note":
                s = rig.status()
                log.append({"screen": req["screen"], "note": req["note"], "t": round(rig.now(), 2),
                            "plc_state": s.get("STATE"), "alarms_word": s.get("ALARMS"),
                            "lvl101_true": round(s["lvl101_true"], 2), "lvl201_true": round(s["lvl201_true"], 2)})
            rig.mark(f"control: {op} {req}")
            body = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", CTRL_PORT), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    log: list = []
    rig = Rig("HMI_demo", ROOT / "results" / "scenarios_hmi", PlantParams(demand_lps=0.3)).start()
    httpd, poller = serve(http_port=HMI_PORT)
    ctrl = control_server(rig, log)
    try:
        r = subprocess.run(["node", str(ROOT / "scripts" / "hmi_screens.mjs"), str(OUT)], timeout=240)
        rc = r.returncode
    finally:
        ctrl.shutdown()
        httpd.shutdown()
        poller.stop()
        rig.stop()
    (OUT / "hmi_session.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(json.dumps(log, indent=1))
    return rc


if __name__ == "__main__":
    sys.exit(main())
