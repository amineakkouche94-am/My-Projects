"""HMI server: status decoding, stale detection and the HTTP API (with a fake PLC connection)."""
import json
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer

from hmi.server import Poller, decode_status, make_handler
from tools.rig import STATUS_FIELDS

RAW = dict(zip(STATUS_FIELDS, [3, 1 | 2 | 8, 0x0001, 0x8001, 653, 275, 0x05, 0b01011101, 0x10, 77, 1, 2, 31,
                               0, 300, 800], strict=True))


def test_decode_status():
    v = decode_status(RAW)
    assert v["state"] == "TRANSFER" and v["auto"] and v["running"] and not v["consumer"] and v["io_comm_ok"]
    assert v["lvl101"] == 65.3 and v["sp_high"] == 80.0
    assert v["outputs"]["P101_RUN"] and v["outputs"]["XV102_OPEN"] and not v["outputs"]["HORN"]
    assert v["interlocks"]["IL5_ESTOP"]
    names = {a["name"]: a for a in v["alarms"]}
    assert names["ESTOP"]["trip"] and names["ESTOP"]["active"] and names["ESTOP"]["unack"]
    assert not names["CMD_REJECTED"]["active"] and names["CMD_REJECTED"]["unack"]
    assert v["first_out"] == "ESTOP"


class FakeClient:
    def __init__(self):
        self.hb, self.frozen, self.sent = 0, False, []

    def status(self):
        if not self.frozen:
            self.hb += 1
        return {**RAW, "PLC_HB": self.hb}

    def command(self, *names):
        self.sent.append(names)
        return 1

    def close(self):
        pass


def test_poller_marks_stale_when_heartbeat_freezes(monkeypatch):
    monkeypatch.setattr("hmi.server.STALE_S", 0.4)
    p = Poller(port=0, period=0.05)
    fake = FakeClient()
    p._connect = lambda: setattr(p, "client", fake)
    p.start()
    time.sleep(0.3)
    assert not p.snapshot()["stale"]
    fake.frozen = True
    time.sleep(0.7)
    assert p.snapshot()["stale"]
    p.stop()


def test_http_api():
    p = Poller(port=0)
    fake = FakeClient()
    p.client, p.raw, p.view = fake, RAW, decode_status(RAW)
    p.last_ok = p.last_hb_change = time.monotonic()
    httpd = ThreadingHTTPServer(("127.0.0.1", 18080), make_handler(p))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        st = json.load(urllib.request.urlopen("http://127.0.0.1:18080/api/status"))
        assert st["state"] == "TRANSFER" and st["stale"] is False
        req = urllib.request.Request("http://127.0.0.1:18080/api/cmd", data=json.dumps({"cmd": "START+STOP"}).encode(),
                                     headers={"Content-Type": "application/json"})
        assert json.load(urllib.request.urlopen(req))["result"] == "OK"
        assert fake.sent == [("START", "STOP")]
        assert b"TT-100" in urllib.request.urlopen("http://127.0.0.1:18080/").read()
    finally:
        httpd.shutdown()
        httpd.server_close()
