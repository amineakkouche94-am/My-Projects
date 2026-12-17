"""TT-100 operator HMI: a small web server that is a Modbus TCP client of the PLC.

    python3 -m hmi.server --plc-port 5020 --http-port 8080

The browser never talks Modbus: this server polls %MW10..%MW25 every 250 ms over one persistent
connection, decodes them for the page (/api/status) and turns button presses into the same command words
the test rig uses (/api/cmd, /api/manual, /api/setpoints). The data are marked stale when the PLC heartbeat
word stops changing for 2 s or a poll fails (REQ-15). The HMI has no protective function.
"""
from __future__ import annotations

import argparse
import json
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sim.process import DI_NAMES
from tools.rig import ALARM_NAMES, INTERLOCK_NAMES, OUTPUT_BITS, RESULT_NAMES, STATE_NAMES, HMIClient

STATIC = Path(__file__).with_name("static")
STALE_S = 2.0
TRIP_MASK = 0x01FF


def decode_status(st: dict) -> dict:
    """Turn the raw status words into what the page shows."""
    mode = st["MODE"]
    return {
        "state": STATE_NAMES.get(st["STATE"], str(st["STATE"])),
        "auto": bool(mode & 1), "running": bool(mode & 2), "consumer": bool(mode & 4), "io_comm_ok": bool(mode & 8),
        "lvl101": st["LVL101"] / 10, "lvl201": st["LVL201"] / 10,
        "sp_low": st["SP_LOW"] / 10, "sp_high": st["SP_HIGH"] / 10,
        "outputs": {n: bool(st["OUTPUTS"] >> i & 1) for i, n in enumerate(OUTPUT_BITS)},
        "inputs": {n: bool(st["INPUTS"] >> i & 1) for i, n in enumerate(DI_NAMES)},
        "interlocks": {n: bool(st["INTERLOCKS"] >> i & 1) for i, n in enumerate(INTERLOCK_NAMES)},
        "alarms": [{"bit": i, "name": n, "trip": bool(TRIP_MASK >> i & 1), "active": bool(st["ALARMS"] >> i & 1),
                    "unack": bool(st["UNACK"] >> i & 1)} for i, n in enumerate(ALARM_NAMES)
                   if (st["ALARMS"] | st["UNACK"]) >> i & 1],
        "first_out": ALARM_NAMES[st["FIRST_OUT"]] if st["FIRST_OUT"] < len(ALARM_NAMES) else None,
        "result": RESULT_NAMES.get(st["RESULT"], str(st["RESULT"])), "result_code": st["RESULT"],
        "p101_starts": st["P101_STARTS"], "p101_run_s": st["P101_RUN_S"], "plc_hb": st["PLC_HB"],
    }


class Poller:
    """Background Modbus poller with heartbeat-based stale detection and an alarm event journal."""

    def __init__(self, port: int, period: float = 0.25):
        self.port, self.period = port, period
        self.client: HMIClient | None = None
        self.raw: dict | None = None
        self.view: dict = {}
        self.last_hb: int | None = None
        self.last_hb_change = 0.0
        self.last_ok = 0.0
        self.journal: list[dict] = []
        self._prev_alarms = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()

    def start(self) -> Poller:
        threading.Thread(target=self._loop, daemon=True).start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _connect(self) -> None:
        try:
            self.client = HMIClient(self.port).connect()
        except ConnectionError:
            self.client = None

    def _loop(self) -> None:
        while not self._stop.is_set():
            if self.client is None:
                self._connect()
            st = self.client.status() if self.client else None
            now = time.monotonic()
            with self._lock:
                if st is None:
                    if self.client:
                        self.client.close()
                    self.client = None
                else:
                    self.raw, self.last_ok = st, now
                    if st["PLC_HB"] != self.last_hb:
                        self.last_hb, self.last_hb_change = st["PLC_HB"], now
                    self._log_alarms(st["ALARMS"])
                    self.view = decode_status(st)
            self._stop.wait(self.period)

    def _log_alarms(self, word: int) -> None:
        changed = word ^ self._prev_alarms
        for i, n in enumerate(ALARM_NAMES):
            if changed >> i & 1 and i != 15:
                self.journal.append({"time": time.strftime("%H:%M:%S"), "alarm": n,
                                     "event": "RAISED" if word >> i & 1 else "CLEARED"})
        self.journal = self.journal[-50:]
        self._prev_alarms = word

    def snapshot(self) -> dict:
        with self._lock:
            now = time.monotonic()
            stale = self.raw is None or now - self.last_ok > STALE_S or now - self.last_hb_change > STALE_S
            return {**self.view, "stale": stale, "journal": list(reversed(self.journal[-12:]))}

    def send(self, fn: str, *args) -> int:
        with self._lock:
            client = self.client
        if client is None:
            return -1
        return getattr(client, fn)(*args)


def make_handler(poller: Poller):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):          # keep the console quiet
            pass

        def _json(self, obj, code=HTTPStatus.OK):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/api/status":
                return self._json(poller.snapshot())
            name = "index.html" if self.path in ("/", "/index.html") else None
            if name is None:
                return self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            body = (STATIC / name).read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
                if self.path == "/api/cmd":
                    code = poller.send("command", *req["cmd"].split("+"))
                elif self.path == "/api/manual":
                    code = poller.send("manual", *req.get("outputs", []))
                elif self.path == "/api/setpoints":
                    code = poller.send("setpoints", float(req["low"]), float(req["high"]))
                else:
                    return self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            except (KeyError, ValueError, ConnectionError) as e:
                return self._json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
            return self._json({"result_code": code, "result": RESULT_NAMES.get(code, str(code))})

    return Handler


def serve(plc_port: int = 5020, http_port: int = 8080) -> tuple[ThreadingHTTPServer, Poller]:
    poller = Poller(plc_port).start()
    httpd = ThreadingHTTPServer(("127.0.0.1", http_port), make_handler(poller))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, poller


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plc-port", type=int, default=5020)
    ap.add_argument("--http-port", type=int, default=8080)
    a = ap.parse_args()
    httpd, _ = serve(a.plc_port, a.http_port)
    print(f"HMI on http://127.0.0.1:{a.http_port}/ (PLC Modbus port {a.plc_port})")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    main()
