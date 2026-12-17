"""Test rig: simulated I/O station + OpenPLC runtime + an HMI-side Modbus client + a timeline recorder.

    with Rig("auto_cycle", out_dir) as rig:
        rig.hmi.command("AUTO"); rig.hmi.command("START")
        t = rig.wait_for(lambda s: s["STATE"] == 3, timeout=10)

Everything runs in real time: the PLC scans every 20 ms, the master polls the station every 100 ms and the
station steps the process every 100 ms. The recorder samples PLC status and plant truth at 10 Hz and the rig
writes timeline.csv, io_station.csv, events.json and runtime.log per scenario.
"""
from __future__ import annotations

import csv
import json
import threading
import time
from collections.abc import Callable
from pathlib import Path

from pymodbus.client import ModbusTcpClient

from sim.io_station import StationThread
from sim.process import PlantParams
from tools.runtime import ACCEPT_GAP_S, PLC_MODBUS_PORT, Runtime

CMD_BITS = {"START": 0x01, "STOP": 0x02, "RESET": 0x04, "ACK": 0x08, "AUTO": 0x10, "MANUAL": 0x20,
            "CONSUMER_ON": 0x40, "CONSUMER_OFF": 0x80}
MAN_BITS = {"P101": 0x1, "XV101": 0x2, "XV102": 0x4, "XV201": 0x8}
STATUS_FIELDS = ("STATE", "MODE", "ALARMS", "UNACK", "LVL101", "LVL201", "OUTPUTS", "INPUTS", "INTERLOCKS",
                 "PLC_HB", "RESULT", "P101_STARTS", "P101_RUN_S", "FIRST_OUT", "SP_LOW", "SP_HIGH")
HR_BASE = 1024                       # %MW0 = holding register 1024 in the OpenPLC Modbus server
STATUS_ADDR = HR_BASE + 10           # %MW10..%MW25
RESULT_ADDR = HR_BASE + 20
STATE_NAMES = {0: "STOPPED", 1: "IDLE", 2: "OPEN_VALVE", 3: "TRANSFER", 4: "STOP_PUMP", 5: "CLOSE_VALVE",
               9: "TRIP"}
RESULT_NAMES = {0: "-", 1: "OK", 2: "START refused: not in AUTO", 3: "START refused: trip latched",
                4: "START refused: permissive missing", 5: "manual request refused in AUTO",
                6: "setpoint out of range", 7: "RESET refused: trip cause present", 8: "conflict: STOP wins"}
ALARM_NAMES = ("ESTOP", "COMM", "LT101_FAULT", "LT201_FAULT", "P101_OVERLOAD", "P101_FEEDBACK",
               "XV102_DISCREPANCY", "LT201_NO_RISE", "LT201_LSHH_DISAGREE", "XV101_DISCREPANCY",
               "XV201_DISCREPANCY", "T101_LOW", "T101_LOW_LOW", "T201_HIGH", "T201_HIGH_HIGH", "CMD_REJECTED")
OUTPUT_BITS = ("P101_RUN", "XV101_OPEN", "XV102_OPEN", "XV201_OPEN", "HORN", "BEACON")
INTERLOCK_NAMES = ("IL1_DRY_RUN", "IL2_NO_PATH", "IL3_T201_OVERFLOW", "IL4_T101_OVERFLOW", "IL5_ESTOP",
                   "IL6_T201_LOW")


def alarm_bit(name: str) -> int:
    return 1 << ALARM_NAMES.index(name)


def alarm_list(word: int) -> list[str]:
    return [n for i, n in enumerate(ALARM_NAMES) if word >> i & 1]


class HMIClient:
    """The HMI side of the PLC: one persistent Modbus TCP connection (thread-safe)."""

    def __init__(self, port: int = PLC_MODBUS_PORT):
        self.client = ModbusTcpClient("127.0.0.1", port=port, timeout=1, retries=1)
        self.lock = threading.Lock()

    def connect(self) -> HMIClient:
        with self.lock:
            if not self.client.connect():
                raise ConnectionError("PLC Modbus server not reachable")
        time.sleep(ACCEPT_GAP_S)
        return self

    def close(self) -> None:
        with self.lock:
            self.client.close()

    def status(self) -> dict | None:
        with self.lock:
            try:
                r = self.client.read_holding_registers(STATUS_ADDR, count=len(STATUS_FIELDS), device_id=1)
            except Exception:                     # noqa: BLE001 - a failed poll is reported as None
                return None
        if r.isError():
            return None
        return dict(zip(STATUS_FIELDS, r.registers, strict=True))

    def read_words(self, mw: int, count: int) -> list[int]:
        with self.lock:
            r = self.client.read_holding_registers(HR_BASE + mw, count=count, device_id=1)
        if r.isError():
            raise ConnectionError(str(r))
        return list(r.registers)

    def _write(self, mw: int, value: int) -> None:
        with self.lock:
            r = self.client.write_register(HR_BASE + mw, value, device_id=1)
        if r.isError():
            raise ConnectionError(str(r))

    def command(self, *names: str, timeout: float = 1.0) -> int:
        """Write command bits (one FC06 write, so several bits arrive in the same scan) and return the result
        code. The result word is cleared first (request/response handshake) so a repeated code is visible."""
        word = 0
        for n in names:
            word |= CMD_BITS[n]
        self._write(20, 0)
        self._write(0, word)
        return self._await_result(timeout)

    def manual(self, *outputs: str, timeout: float = 1.0) -> int:
        word = 0
        for n in outputs:
            word |= MAN_BITS[n]
        self._write(20, 0)
        self._write(1, word)
        return self._await_result(timeout, allow_none=True)

    def setpoints(self, low_pct: float, high_pct: float, timeout: float = 1.0) -> int:
        self._write(20, 0)
        with self.lock:
            r = self.client.write_registers(HR_BASE + 2, [round(low_pct * 10), round(high_pct * 10)], device_id=1)
        if r.isError():
            raise ConnectionError(str(r))
        return self._await_result(timeout)

    def _await_result(self, timeout: float, allow_none: bool = False) -> int:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            time.sleep(0.04)
            v = self.read_words(20, 1)[0]
            if v:
                return v
        return 0 if allow_none else -1


class Rig:
    def __init__(self, name: str, out_dir: Path, params: PlantParams | None = None, sample_s: float = 0.1):
        self.name, self.out_dir = name, out_dir / name
        self.params = params or PlantParams()
        self.sample_s = sample_s
        self.rows: list[dict] = []
        self.marks: list[tuple[float, str]] = []
        self._stop = threading.Event()
        self._sampler: threading.Thread | None = None
        self.t0 = 0.0
        self.last: dict = {}
        self.runtime: Runtime | None = None
        self.station: StationThread | None = None
        self.hmi: HMIClient | None = None

    # ---- lifecycle
    def start(self) -> Rig:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        for f in ("runtime.log", "io_station.csv"):
            (self.out_dir / f).unlink(missing_ok=True)
        self.station = StationThread(params=self.params, log_path=self.out_dir / "io_station.csv").start()
        self.t0 = self.station.station._t0          # one time base for rig marks and station events
        self.start_runtime()
        self._sampler = threading.Thread(target=self._sample_loop, daemon=True)
        self._sampler.start()
        return self

    def start_runtime(self) -> None:
        self.runtime = Runtime(self.out_dir / "runtime.log").start()
        self.hmi = HMIClient().connect()
        self.mark("PLC runtime started")

    def kill_runtime(self) -> None:
        """Controller power loss: SIGKILL, the HMI connection drops with it."""
        self.mark("PLC runtime killed (power loss)")
        hmi, self.hmi = self.hmi, None
        if hmi:
            hmi.close()
        self.runtime.kill()

    def stop(self) -> None:
        self._stop.set()
        if self._sampler:
            self._sampler.join(3)
        if self.hmi:
            self.hmi.close()
        if self.runtime:
            self.runtime.stop()
        if self.station:
            self.station.stop()
        self._write_outputs()

    def __enter__(self) -> Rig:
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    # ---- observation
    def now(self) -> float:
        return time.monotonic() - self.t0

    def mark(self, text: str) -> None:
        self.marks.append((round(self.now(), 2), text))

    def _sample_loop(self) -> None:
        nxt = time.monotonic()
        while not self._stop.is_set():
            st = self.hmi.status() if self.hmi else None
            snap = self.station.snapshot()
            row = {"t": round(self.now(), 2), "plc_ok": st is not None}
            row.update(st or dict.fromkeys(STATUS_FIELDS, ""))
            row.update({"lvl101_true": round(snap["lvl101"], 3), "lvl201_true": round(snap["lvl201"], 3),
                        "pump_running": int(snap["pump_running"]), "watchdog": int(snap["watchdog"]),
                        "dry_run_s": round(snap["dry_run_s"], 3), "spilled_l": round(snap["spilled_l"], 4),
                        **{f"coil_{k}": int(v) for k, v in snap["coils"].items()},
                        **{f"pos_{k}": round(v, 2) for k, v in snap["valve_pos"].items()}})
            self.rows.append(row)
            self.last = row
            nxt += self.sample_s
            self._stop.wait(max(0.0, nxt - time.monotonic()))

    def status(self) -> dict:
        """Fresh PLC status merged with plant truth."""
        st = self.hmi.status() if self.hmi else None
        snap = self.station.snapshot()
        out = dict(st or {})
        out.update({"plc_ok": st is not None, "lvl101_true": snap["lvl101"], "lvl201_true": snap["lvl201"],
                    "pump_running": snap["pump_running"], "watchdog": snap["watchdog"], "coils": snap["coils"],
                    "valve_pos": snap["valve_pos"], "dry_run_s": snap["dry_run_s"], "spilled_l": snap["spilled_l"]})
        return out

    def wait_for(self, pred: Callable[[dict], bool], timeout: float, poll: float = 0.05) -> float | None:
        """Wait until pred(status) holds; return the rig time at which it was seen, None on timeout."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            s = self.status()
            try:
                if pred(s):
                    return round(self.now(), 2)
            except (KeyError, TypeError):
                pass
            time.sleep(poll)
        return None

    def hold(self, seconds: float) -> None:
        time.sleep(seconds)

    # ---- packet capture of the real Modbus traffic (tcpdump on the loopback interface)
    def capture_start(self, pcap: Path) -> bool:
        import shutil
        import subprocess
        if not shutil.which("tcpdump"):
            return False
        pcap.parent.mkdir(parents=True, exist_ok=True)
        self._tcpdump = subprocess.Popen(["tcpdump", "-i", "lo", "-U", "-n", "-w", str(pcap),
                                          f"tcp port 5502 or tcp port {PLC_MODBUS_PORT}"],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.0)
        self.mark(f"packet capture started ({pcap.name})")
        return True

    def capture_stop(self) -> None:
        p = getattr(self, "_tcpdump", None)
        if p and p.poll() is None:
            time.sleep(0.3)
            p.terminate()
            p.wait(5)
            self.mark("packet capture stopped")

    def _write_outputs(self) -> None:
        if self.rows:
            with open(self.out_dir / "timeline.csv", "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(self.rows[0].keys()), lineterminator="\n")
                w.writeheader()
                w.writerows(self.rows)
        events = {"rig": self.marks, "io_station": self.station.station.events if self.station else []}
        (self.out_dir / "events.json").write_text(json.dumps(events, indent=1), encoding="utf-8")
