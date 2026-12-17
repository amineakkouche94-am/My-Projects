"""Virtual commissioning scenarios (site-acceptance style) for TT-100 -- run against the real OpenPLC runtime.

Each scenario starts a fresh rig (I/O station + runtime + HMI client), drives it the way an operator or a
fault would, and returns checks traced to docs/requirements.md. Timing bounds are derived in
docs/verification-plan.md from the configured cycle times (scan 20 ms, master poll 100 ms, station tick
100 ms, watchdogs 1 s) plus a stated margin. Results are written to results/ by scripts/run_scenarios.py.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sim.process import PlantParams
from tools.rig import Rig, alarm_bit, alarm_list

TRIPS = 0x01FF


@dataclass
class Check:
    cid: str
    req: str
    text: str
    passed: bool
    observed: str


@dataclass
class Outcome:
    name: str
    title: str
    checks: list[Check] = field(default_factory=list)
    measurements: dict = field(default_factory=dict)
    duration_s: float = 0.0
    error: str = ""

    def check(self, req: str, text: str, passed: bool, observed: object) -> bool:
        self.checks.append(Check(f"{self.name}.{len(self.checks) + 1:02d}", req, text, bool(passed), str(observed)))
        return bool(passed)

    @property
    def passed(self) -> bool:
        return not self.error and all(c.passed for c in self.checks)


# ---------------------------------------------------------------------------------------------- helpers
def rows_between(rig: Rig, t0: float, t1: float = 1e9) -> list[dict]:
    return [r for r in rig.rows if t0 <= r["t"] <= t1]


def first_row(rig: Rig, pred: Callable[[dict], bool], after: float = 0.0) -> dict | None:
    for r in rig.rows:
        if r["t"] >= after and r["plc_ok"] is not None:
            try:
                if pred(r):
                    return r
            except (TypeError, KeyError):
                continue
    return None


def plant_first(rig: Rig, pred: Callable[[dict], bool], after: float = 0.0) -> dict | None:
    """First timeline row satisfying a plant-side predicate (no PLC status needed)."""
    for r in rig.rows:
        if r["t"] >= after and pred(r):
            return r
    return None


def oracles(rig: Rig, o: Outcome) -> None:
    """Process safety outcomes that must hold in every scenario (truth from the process model)."""
    dry = max((r["dry_run_s"] for r in rig.rows), default=0.0)
    spill = max((r["spilled_l"] for r in rig.rows), default=0.0)
    o.check("REQ-07", "P-101 never ran dry (dry-run time from the process model)", dry == 0.0, f"{dry:.2f} s")
    o.check("REQ-08", "no tank overflowed (spilled volume from the process model)", spill == 0.0, f"{spill:.3f} L")
    o.measurements["peak_lvl101_pct"] = round(max(r["lvl101_true"] for r in rig.rows), 2)
    o.measurements["peak_lvl201_pct"] = round(max(r["lvl201_true"] for r in rig.rows), 2)


def start_transfer(rig: Rig, o: Outcome, timeout: float = 6.0) -> float | None:
    r1 = rig.hmi.command("AUTO")
    r2 = rig.hmi.command("START")
    t = rig.wait_for(lambda s: s["STATE"] == 3 and s["pump_running"], timeout)
    o.check("REQ-01", "AUTO + START reach TRANSFER with P-101 running", r1 == 1 and r2 == 1 and t is not None,
            f"results {r1}/{r2}, transfer at {t} s")
    return t


def recover(rig: Rig, o: Outcome, fault: str | None, arg: object = True, expect_state=(1, 2, 3)) -> None:
    """Repair the fault, acknowledge, reset and restart: the documented recovery procedure."""
    if fault:
        rig.station.clear(fault)
        rig.mark(f"fault {fault} repaired")
    rig.hold(0.5)
    ack = rig.hmi.command("ACK")
    res = rig.hmi.command("RESET")
    st = rig.hmi.command("START")
    t = rig.wait_for(lambda s: s["STATE"] in expect_state and not (s["ALARMS"] & TRIPS), 6)
    o.check("REQ-14", "after repair: ACK, RESET and START are accepted and the unit runs again",
            ack == 1 and res == 1 and st == 1 and t is not None, f"ACK {ack}, RESET {res}, START {st}, running at {t}")


def wait_trip(rig: Rig, name: str, timeout: float) -> float | None:
    return rig.wait_for(lambda s: s["STATE"] == 9 and s["ALARMS"] & alarm_bit(name), timeout)


def safe_state_check(rig: Rig, o: Outcome, req: str, after: float, settle: float = 0.5) -> None:
    """All process outputs de-energised at the station once the trip is latched."""
    t = rig.wait_for(lambda s: not any(s["coils"][c] for c in ("P101_RUN", "XV101_OPEN", "XV102_OPEN",
                                                                  "XV201_OPEN")), 2.0)
    s = rig.status()
    o.check(req, "safe state: every process output de-energised, beacon on",
            t is not None and s["coils"]["BEACON"] and not s["pump_running"],
            f"outputs off at {t} s, beacon {int(s['coils']['BEACON'])}, pump running {int(s['pump_running'])}")


# ---------------------------------------------------------------------------------------------- scenarios
def s01_auto_cycle(rig: Rig, o: Outcome) -> None:
    t_tr = start_transfer(rig, o)
    t2 = first_row(rig, lambda r: r["STATE"] == 2)
    bad = [r for r in rig.rows if r["coil_P101_RUN"] and r["pos_XV102"] < 0.99]
    o.check("REQ-01", "P-101 is energised only after XV-102 is confirmed open (ZSO-102)", not bad,
            f"{len(bad)} samples with pump commanded and valve not open")
    t4 = rig.wait_for(lambda s: s["STATE"] == 4, 45)
    lvl_at_stop = rig.status()["lvl201_true"]
    o.check("REQ-01", "transfer stops when T-201 reaches SP_HIGH = 80 %", t4 is not None and lvl_at_stop >= 79.5,
            f"STOP_PUMP at {t4} s, T-201 {lvl_at_stop:.2f} %")
    t1 = rig.wait_for(lambda s: s["STATE"] == 1, 6)
    rig.hold(0.5)                      # let the recorder catch up before the timeline is analysed
    peak = max(r["lvl201_true"] for r in rig.rows)
    o.check("REQ-01", "T-201 overshoot after the stop is below 1.5 % (pump stop latency)", peak <= 81.5,
            f"peak {peak:.2f} %")
    # shutdown order (REQ-02): pump off, feedback lost, >= 1 s, then the valve closes
    t_fb_off = plant_first(rig, lambda r: not r["pump_running"], after=t4 or 0)
    t_v_off = plant_first(rig, lambda r: not r["coil_XV102_OPEN"], after=t4 or 0)
    gap = (t_v_off["t"] - t_fb_off["t"]) if t_fb_off and t_v_off else None
    # PLC dwell in S4 is 1.0 s; coil writes are quantised to the 100 ms master poll and the timeline to 100 ms
    # samples, so the observable gap is 1.0 s +/- 0.2 s (docs/verification-plan.md, bound B-2)
    o.check("REQ-02", "XV-102 closes after P-101 stopped, observable gap >= 0.8 s (1 s PLC dwell)",
            gap is not None and gap >= 0.8, f"gap {gap:.2f} s" if gap is not None else "not observed")
    r_idle = first_row(rig, lambda r: r["STATE"] == 1, after=t4 or 0)
    o.check("REQ-01", "sequence returns to IDLE only once XV-102 is fully closed",
            t1 is not None and r_idle is not None and r_idle["pos_XV102"] <= 0.01,
            f"IDLE at {t1} s, XV-102 position {r_idle['pos_XV102']:.2f}" if r_idle else "IDLE not reached")
    # refill (REQ-03): XV-101 opened when T-101 fell below 40 %
    r_ref = plant_first(rig, lambda r: r["coil_XV101_OPEN"] == 1)
    o.check("REQ-03", "T-101 refill (XV-101) opens when T-101 < 40 % while running",
            r_ref is not None and r_ref["lvl101_true"] < 40.5,
            f"opened at T-101 {r_ref['lvl101_true']:.2f} %" if r_ref else "never opened")
    # consumer (REQ-04)
    rc = rig.hmi.command("CONSUMER_ON")
    tc = rig.wait_for(lambda s: s["coils"]["XV201_OPEN"] and s["MODE"] & 4, 2)
    o.check("REQ-04", "CONSUMER_ON opens XV-201 while running", rc == 1 and tc is not None,
            f"result {rc}, open at {tc}")
    # second cycle triggered by the consumer draw
    t_c2 = rig.wait_for(lambda s: s["STATE"] == 3 and s["pump_running"], 45)
    # the start counter counts the PLC-side run feedback edge, one I/O poll after the plant
    rig.wait_for(lambda s: s["P101_STARTS"] >= 2, 1.0)
    starts = rig.status()["P101_STARTS"]
    o.check("REQ-01", "a new cycle starts when T-201 falls to SP_LOW = 30 % (second pump start counted)",
            t_c2 is not None and starts == 2, f"transfer at {t_c2} s, starts {starts}")
    rig.hold(2.0)
    # orderly shutdown by STOP while transferring
    t_stop = rig.now()
    rs = rig.hmi.command("STOP")
    t0 = rig.wait_for(lambda s: s["STATE"] == 0, 8)
    rig.hold(0.5)
    fb = plant_first(rig, lambda r: not r["pump_running"], after=t_stop)
    vo = plant_first(rig, lambda r: not r["coil_XV102_OPEN"], after=t_stop)
    xo = plant_first(rig, lambda r: not r["coil_XV101_OPEN"] and not r["coil_XV201_OPEN"], after=t_stop)
    gap2 = (vo["t"] - fb["t"]) if fb and vo else None
    o.check("REQ-02", "STOP in TRANSFER: pump stops first, XV-102 closes >= 0.8 s later, unit ends STOPPED",
            rs == 1 and t0 is not None and gap2 is not None and gap2 >= 0.8,
            f"result {rs}, STOPPED at {t0} s, gap {gap2:.2f} s" if gap2 is not None else f"result {rs}")
    dead = [r for r in rig.rows if r["pump_running"] and not r["coil_XV102_OPEN"]]
    o.check("REQ-02", "XV-102 is never commanded closed while P-101 is running (no dead-heading)", not dead,
            f"{len(dead)} samples")
    r_s0 = first_row(rig, lambda r: r["STATE"] == 0, after=t_stop)
    o.check("REQ-02", "after STOP the unit reports STOPPED only once XV-102 is fully closed",
            r_s0 is not None and r_s0["pos_XV102"] <= 0.01,
            f"XV-102 position {r_s0['pos_XV102']:.2f} at STOPPED" if r_s0 else "not reached")
    o.check("REQ-03", "refill and consumer valves close when the unit is stopped", xo is not None and
            xo["t"] - t_stop < 0.6, f"closed {xo['t'] - t_stop:.2f} s after STOP" if xo else "not closed")
    # status accuracy and scan rate (REQ-16, REQ-17)
    ok = [r for r in rig.rows if r["plc_ok"] and r["LVL101"] != ""]
    err = max(max(abs(r["LVL101"] / 10 - r["lvl101_true"]), abs(r["LVL201"] / 10 - r["lvl201_true"])) for r in ok)
    o.check("REQ-16", "HMI level values track the process within 1.0 % (includes 100 ms poll age)", err <= 1.0,
            f"max |HMI - true| = {err:.2f} %")
    a, b = ok[5], ok[-1]
    rate = ((b["PLC_HB"] - a["PLC_HB"]) % 65536) / (b["t"] - a["t"])
    o.check("REQ-17", "PLC task runs at 50 scans/s (20 ms interval), from the PLC heartbeat word",
            48.0 <= rate <= 52.0, f"{rate:.2f} scans/s over {b['t'] - a['t']:.1f} s")
    o.measurements.update({"transfer_at_s": t_tr, "open_valve_at_s": t2["t"] if t2 else None,
                           "fill_stop_lvl201_pct": round(lvl_at_stop, 2),
                           "shutdown_gap_s": round(gap, 2) if gap is not None else None,
                           "shutdown_gap2_s": round(gap2, 2) if gap2 is not None else None,
                           "hmi_level_max_err_pct": round(err, 3), "scan_rate_hz": round(rate, 2)})
    oracles(rig, o)


def s02_manual_overflow(rig: Rig, o: Outcome) -> None:
    s = rig.status()
    o.check("REQ-13", "after power-up the unit is in MANUAL, STOPPED, outputs off",
            s["MODE"] & 1 == 0 and s["STATE"] == 0 and s["OUTPUTS"] & 0x0F == 0,
            f"MODE {s['MODE']}, STATE {s['STATE']}")
    rig.hmi.manual("XV101")
    t = rig.wait_for(lambda s: s["coils"]["XV101_OPEN"] and s["valve_pos"]["XV101"] >= 0.999, 2.5)
    o.check("REQ-05", "MANUAL: operator opens XV-101 from the HMI", t is not None, f"open at {t} s")
    rig.hmi.manual("P101")
    rig.hold(2.0)
    s = rig.status()
    o.check("REQ-05", "MANUAL: P-101 alone is refused by interlock IL2 (no open path)",
            not s["coils"]["P101_RUN"] and s["INTERLOCKS"] & 0x02, f"pump coil {int(s['coils']['P101_RUN'])}, "
            f"interlocks 0x{s['INTERLOCKS']:02X}")
    t_req = rig.now()
    rig.hmi.manual("XV102", "P101")
    tp = rig.wait_for(lambda s: s["pump_running"], 4)
    o.check("REQ-05", "MANUAL: XV-102 + P-101 starts the pump once the valve is open", tp is not None,
            f"pump running {tp - t_req:.2f} s after the request" if tp else "not started")
    t_il3 = rig.wait_for(lambda s: s["INTERLOCKS"] & 0x04 and not s["pump_running"], 15)
    s = rig.status()
    o.check("REQ-08", "IL3 stops P-101 and closes XV-102 at the T-201 overflow limit, in MANUAL too",
            t_il3 is not None and not s["coils"]["XV102_OPEN"], f"stopped at {t_il3} s, T-201 {s['lvl201_true']:.2f} %")
    rig.hold(1.5)
    s = rig.status()
    o.check("REQ-14", "T-201 high and high-high are raised as warnings (no trip)",
            s["ALARMS"] & alarm_bit("T201_HIGH") and s["ALARMS"] & alarm_bit("T201_HIGH_HIGH")
            and not s["ALARMS"] & TRIPS, ", ".join(alarm_list(s["ALARMS"])))
    o.measurements["il3_stop_lvl201_pct"] = round(s["lvl201_true"], 2)
    rig.hmi.manual()
    oracles(rig, o)


def s03_manual_dry_run(rig: Rig, o: Outcome) -> None:
    rig.hmi.manual("XV102", "P101")
    tp = rig.wait_for(lambda s: s["pump_running"], 4)
    t_il1 = rig.wait_for(lambda s: s["INTERLOCKS"] & 0x01 and not s["pump_running"], 12)
    s = rig.status()
    o.check("REQ-07", "IL1 stops P-101 on T-101 low-low (LSL-101) before the pump runs dry",
            tp is not None and t_il1 is not None and s["lvl101_true"] > rig.params.pump_min_suction_pct,
            f"stopped at {t_il1} s with T-101 {s['lvl101_true']:.2f} %")
    rig.hmi.manual("XV102", "P101")
    rig.hold(2.0)
    s = rig.status()
    o.check("REQ-07", "a new manual start request is refused while IL1 is active", not s["coils"]["P101_RUN"],
            f"pump coil {int(s['coils']['P101_RUN'])}")
    o.check("REQ-14", "T-101 low and low-low warnings are raised",
            s["ALARMS"] & alarm_bit("T101_LOW") and s["ALARMS"] & alarm_bit("T101_LOW_LOW"),
            ", ".join(alarm_list(s["ALARMS"])))
    o.measurements["il1_stop_lvl101_pct"] = round(s["lvl101_true"], 2)
    rig.hmi.manual()
    oracles(rig, o)


def s04_auto_low_level(rig: Rig, o: Outcome) -> None:
    rig.station.inject("valve_stuck_closed", "XV101")
    start_transfer(rig, o)
    t4 = rig.wait_for(lambda s: s["STATE"] == 4, 25)
    s = rig.status()
    o.check("REQ-01", "transfer ends when T-101 falls to 15 % (low-level end of transfer)",
            t4 is not None and 13.5 <= s["lvl101_true"] <= 15.5, f"STOP_PUMP at {t4} s, T-101 {s['lvl101_true']:.2f} %")
    t1 = rig.wait_for(lambda s: s["STATE"] == 1, 6)
    rig.hold(4.0)
    s = rig.status()
    o.check("REQ-01", "the sequence waits in IDLE while T-101 <= 20 % (no restart)",
            t1 is not None and s["STATE"] == 1 and not s["pump_running"], f"STATE {s['STATE']}")
    o.check("REQ-11", "refill valve failure gives the XV-101 discrepancy warning, not a trip",
            s["ALARMS"] & alarm_bit("XV101_DISCREPANCY") and not s["ALARMS"] & TRIPS,
            ", ".join(alarm_list(s["ALARMS"])))
    o.check("REQ-14", "T-101 low warning raised", s["ALARMS"] & alarm_bit("T101_LOW"), f"0x{s['ALARMS']:04X}")
    o.measurements["low_end_lvl101_pct"] = round(min(r["lvl101_true"] for r in rig.rows), 2)
    oracles(rig, o)


def s05_operator_commands(rig: Rig, o: Outcome) -> None:
    r = rig.hmi.command("START")
    o.check("REQ-06", "START in MANUAL is refused (code 2)", r == 2, r)
    r = rig.hmi.command("AUTO")
    m = rig.hmi.manual("P101")
    s = rig.status()
    o.check("REQ-06", "manual output request in AUTO is refused and cleared (code 5)",
            m == 5 and rig.hmi.read_words(1, 1)[0] == 0 and not s["coils"]["P101_RUN"], f"code {m}")
    r = rig.hmi.command("START", "STOP")
    rig.hold(0.3)
    s = rig.status()
    o.check("REQ-06", "START and STOP in the same write: STOP wins (code 8), unit not running",
            r == 8 and not s["MODE"] & 2, f"code {r}, MODE {s['MODE']}")
    for low, high in ((40, 45), (2, 50), (30, 95)):
        r = rig.hmi.setpoints(low, high)
        sp = rig.hmi.read_words(2, 2)
        o.check("REQ-06", f"setpoints {low}/{high} % refused (code 6) and restored to 30/80 %",
                r == 6 and sp == [300, 800], f"code {r}, words {sp}")
    r = rig.hmi.setpoints(25, 85)
    s = rig.status()
    o.check("REQ-06", "valid setpoints 25/85 % accepted (code 1) and echoed", r == 1 and
            (s["SP_LOW"], s["SP_HIGH"]) == (250, 850), f"code {r}, echo {s['SP_LOW']}/{s['SP_HIGH']}")
    r = rig.hmi.command("AUTO", "MANUAL")
    s = rig.status()
    o.check("REQ-06", "AUTO and MANUAL in the same write: MANUAL wins", r == 1 and not s["MODE"] & 1,
            f"MODE {s['MODE']}")
    s = rig.status()
    o.check("REQ-14", "each refused command raised an unacknowledged CMD_REJECTED alarm and the horn",
            s["UNACK"] & alarm_bit("CMD_REJECTED") and s["coils"]["HORN"], f"UNACK 0x{s['UNACK']:04X}")
    r = rig.hmi.command("ACK")
    rig.hold(0.3)
    s = rig.status()
    o.check("REQ-14", "ACK clears the unacknowledged flags and silences the horn",
            r == 1 and s["UNACK"] == 0 and not s["coils"]["HORN"], f"UNACK 0x{s['UNACK']:04X}")
    oracles(rig, o)


def s06_estop(rig: Rig, o: Outcome, pcap: Path | None = None) -> None:
    start_transfer(rig, o)
    rig.hold(1.0)
    capturing = rig.capture_start(pcap) if pcap else False
    rig.hold(1.0)
    t_in = rig.now()
    rig.station.inject("estop")
    rig.mark("E-stop pressed")
    t_trip = wait_trip(rig, "ESTOP", 2)
    rig.hold(0.5)                      # let the 10 Hz recorder catch up before the timeline is analysed
    pump_off = plant_first(rig, lambda r: not r["pump_running"], after=t_in)
    o.check("REQ-09", "E-stop removes pump power through the hardwired chain (within one 100 ms plant step)",
            pump_off is not None and pump_off["t"] - t_in <= 0.25,
            f"pump stopped {pump_off['t'] - t_in:.2f} s after the press" if pump_off else "pump not stopped")
    o.check("REQ-09", "PLC trips on ESTOP within 0.5 s of the press", t_trip is not None and t_trip - t_in <= 0.5,
            f"trip seen {t_trip - t_in:.2f} s after the press" if t_trip else "no trip")
    safe_state_check(rig, o, "REQ-09", t_in)
    rig.hold(1.5)
    if capturing:
        rig.capture_stop()
    s = rig.status()
    o.check("REQ-14", "first-out is ESTOP (0), horn on until ACK", s["FIRST_OUT"] == 0 and s["coils"]["HORN"],
            f"first-out {s['FIRST_OUT']}")
    r = rig.hmi.command("RESET")
    o.check("REQ-14", "RESET while the E-stop is still pressed is refused (code 7)", r == 7, r)
    r = rig.hmi.command("START")
    o.check("REQ-06", "START with a latched trip is refused (code 3)", r == 3, r)
    rig.station.clear("estop")
    rig.mark("E-stop released")
    rig.hold(2.0)
    s = rig.status()
    o.check("REQ-09", "releasing the E-stop does not restart anything (trip stays latched)",
            s["STATE"] == 9 and not s["pump_running"] and not any(rig.status()["coils"][c] for c in
                                                                   ("P101_RUN", "XV102_OPEN")), f"STATE {s['STATE']}")
    recover(rig, o, None)
    o.measurements.update({"estop_to_pump_off_s": round(pump_off["t"] - t_in, 2) if pump_off else None,
                           "estop_to_plc_trip_s": round(t_trip - t_in, 2) if t_trip else None})
    oracles(rig, o)


def s07_comm_loss(rig: Rig, o: Outcome) -> None:
    start_transfer(rig, o)
    rig.hold(1.0)
    t_down = rig.now()
    rig.station.set_link(False)
    rig.mark("I/O station link down")
    t_alarm = rig.wait_for(lambda s: s["ALARMS"] & alarm_bit("COMM") and not s["MODE"] & 8, 3)
    o.check("REQ-10", "PLC detects the loss (frozen I/O heartbeat) and trips COMM within 1.5 s",
            t_alarm is not None and t_alarm - t_down <= 1.5, f"{t_alarm - t_down:.2f} s" if t_alarm else "not detected")
    rig.hold(3.0)                      # timeline rows of the outage are complete after this
    wd = plant_first(rig, lambda r: r["watchdog"] == 1, after=t_down)
    pump = plant_first(rig, lambda r: not r["pump_running"], after=t_down)
    o.check("REQ-10", "I/O station module watchdog de-energises its outputs within 1.5 s (no master writes)",
            wd is not None and wd["t"] - t_down <= 1.5 and pump is not None,
            f"watchdog {wd['t'] - t_down:.2f} s, pump stopped {pump['t'] - t_down:.2f} s" if wd and pump else "no")
    t_up = rig.now()
    rig.station.set_link(True)
    rig.mark("I/O station link restored")
    t_ok = rig.wait_for(lambda s: s["MODE"] & 8, 5)
    rig.hold(3.0)
    after = rows_between(rig, t_up)
    restarted = any(r["pump_running"] or r["coil_XV102_OPEN"] for r in after)
    s = rig.status()
    o.check("REQ-10", "after the link returns, communication is healthy again but nothing restarts by itself",
            t_ok is not None and not restarted and s["STATE"] == 9, f"comm ok after {t_ok - t_up:.2f} s, "
            f"STATE {s['STATE']}" if t_ok else "comm not restored")
    logs = (rig.out_dir / "runtime.log").read_text(errors="replace")
    o.check("REQ-10", "the OpenPLC Modbus master logged the failure and the reconnection",
            "Attempting to reconnect" in logs and logs.count("Connected to MB device RIO1") >= 2,
            f"reconnect attempts logged: {logs.count('Attempting to reconnect')}")
    recover(rig, o, None)
    o.measurements.update({"comm_loss_detect_s": round(t_alarm - t_down, 2) if t_alarm else None,
                           "station_watchdog_s": round(wd["t"] - t_down, 2) if wd else None})
    oracles(rig, o)


def s08_restart(rig: Rig, o: Outcome) -> None:
    start_transfer(rig, o)
    rig.hold(1.0)
    t_kill = rig.now()
    rig.kill_runtime()
    wd = None
    t_end = time.monotonic() + 3
    while time.monotonic() < t_end and wd is None:
        time.sleep(0.05)
        wd = plant_first(rig, lambda r: r["watchdog"] == 1 and not r["pump_running"], after=t_kill)
    o.check("REQ-13", "controller power loss: station watchdog stops the pump within 1.5 s",
            wd is not None and wd["t"] - t_kill <= 1.5, f"{wd['t'] - t_kill:.2f} s" if wd else "not stopped")
    rig.hold(2.0)
    t_restart = rig.now()
    rig.start_runtime()
    rig.hold(4.0)
    s = rig.status()
    after = rows_between(rig, t_restart)
    o.check("REQ-13", "after restart the PLC is STOPPED in MANUAL with outputs off and comm healthy",
            s["STATE"] == 0 and not s["MODE"] & 1 and s["MODE"] & 8 and not any(
                r["pump_running"] or r["coil_XV102_OPEN"] for r in after), f"STATE {s['STATE']}, MODE {s['MODE']}")
    o.check("REQ-13", "no COMM trip is latched by a normal restart (2 s start-up window)",
            not s["ALARMS"] & TRIPS, ", ".join(alarm_list(s["ALARMS"])) or "none")
    t = start_transfer(rig, o)
    o.measurements.update({"powerloss_to_pump_off_s": round(wd["t"] - t_kill, 2) if wd else None,
                           "restart_to_transfer_s": round(t - t_restart, 2) if t else None})
    oracles(rig, o)


def s09_pump_no_start(rig: Rig, o: Outcome) -> None:
    rig.station.inject("pump_no_start")
    rig.hmi.command("AUTO")
    rig.hmi.command("START")
    t3 = rig.wait_for(lambda s: s["STATE"] == 3, 6)
    t_trip = wait_trip(rig, "P101_FEEDBACK", 5)
    d = (t_trip - t3) if t3 and t_trip else None
    o.check("REQ-11", "pump without run feedback trips P101_FEEDBACK 2 s after the start command",
            d is not None and 1.9 <= d <= 2.6, f"{d:.2f} s after TRANSFER" if d else "no trip")
    safe_state_check(rig, o, "REQ-11", t_trip or 0)
    s = rig.status()
    o.check("REQ-14", "first-out is P101_FEEDBACK (5)", s["FIRST_OUT"] == 5, s["FIRST_OUT"])
    recover(rig, o, "pump_no_start")
    o.measurements["pump_feedback_detect_s"] = round(d, 2) if d else None
    oracles(rig, o)


def s10_pump_overload(rig: Rig, o: Outcome) -> None:
    start_transfer(rig, o)
    rig.hold(1.0)
    t_in = rig.now()
    rig.station.inject("pump_overload")
    t_trip = wait_trip(rig, "P101_OVERLOAD", 2)
    rig.hold(0.5)
    pump = plant_first(rig, lambda r: not r["pump_running"], after=t_in)
    o.check("REQ-11", "overload relay opens the contactor (hardwired) and the PLC trips within 0.5 s",
            t_trip is not None and t_trip - t_in <= 0.5 and pump is not None and pump["t"] - t_in <= 0.25,
            f"trip {t_trip - t_in:.2f} s, pump off {pump['t'] - t_in:.2f} s" if t_trip and pump else "no")
    safe_state_check(rig, o, "REQ-11", t_in)
    r = rig.hmi.command("RESET")
    o.check("REQ-14", "RESET refused while the overload relay is still tripped (code 7)", r == 7, r)
    recover(rig, o, "pump_overload")
    o.measurements["overload_detect_s"] = round(t_trip - t_in, 2) if t_trip else None
    oracles(rig, o)


def s11_xv102_stuck(rig: Rig, o: Outcome) -> None:
    rig.station.inject("valve_stuck_closed", "XV102")
    rig.hmi.command("AUTO")
    rig.hmi.command("START")
    t2 = rig.wait_for(lambda s: s["STATE"] == 2, 4)
    t_trip = wait_trip(rig, "XV102_DISCREPANCY", 6)
    d = (t_trip - t2) if t2 and t_trip else None
    o.check("REQ-11", "XV-102 that does not open trips XV102_DISCREPANCY 3 s after the command",
            d is not None and 2.9 <= d <= 3.6, f"{d:.2f} s after OPEN_VALVE" if d else "no trip")
    never = not any(r["coil_P101_RUN"] for r in rig.rows)
    o.check("REQ-01", "P-101 was never energised (IL2: no confirmed open path)", never, "pump coil never set"
            if never else "pump coil was set")
    safe_state_check(rig, o, "REQ-11", t_trip or 0)
    recover(rig, o, "valve_stuck_closed")
    o.measurements["xv102_detect_s"] = round(d, 2) if d else None
    oracles(rig, o)


def s12_xv201_stuck(rig: Rig, o: Outcome) -> None:
    rig.station.inject("valve_stuck_closed", "XV201")
    rig.hmi.command("AUTO")
    rig.hmi.command("START")
    rig.hmi.command("CONSUMER_ON")
    t_w = rig.wait_for(lambda s: s["ALARMS"] & alarm_bit("XV201_DISCREPANCY"), 6)
    rig.hold(1.0)
    s = rig.status()
    o.check("REQ-11", "consumer valve failure raises the XV201_DISCREPANCY warning",
            t_w is not None, f"warning at {t_w} s")
    o.check("REQ-11", "a warning does not trip the unit (still running, IDLE)", s["STATE"] == 1 and s["MODE"] & 2
            and not s["ALARMS"] & TRIPS, f"STATE {s['STATE']}, MODE {s['MODE']}")
    rig.station.clear("valve_stuck_closed")
    t_c = rig.wait_for(lambda s: not s["ALARMS"] & alarm_bit("XV201_DISCREPANCY"), 4)
    o.check("REQ-14", "the warning clears by itself once the valve works (warnings are not latched)",
            t_c is not None, f"cleared at {t_c} s")
    oracles(rig, o)


def s13_lt201_stuck(rig: Rig, o: Outcome) -> None:
    t_tr = start_transfer(rig, o)
    rig.station.inject("lt_stuck", "LT201")
    t_trip = wait_trip(rig, "LT201_NO_RISE", 20)
    pump_on = first_row(rig, lambda r: r["pump_running"] == 1)
    d = (t_trip - pump_on["t"]) if t_trip and pump_on else None
    o.check("REQ-12", "frozen LT-201 during transfer trips LT201_NO_RISE after the 15 s window",
            d is not None and 14.8 <= d <= 16.0, f"{d:.2f} s after the pump started" if d else "no trip")
    safe_state_check(rig, o, "REQ-12", t_trip or 0)
    s = rig.status()
    o.check("REQ-08", "real T-201 level stayed below the high-high switch", s["lvl201_true"] < 95.0,
            f"{s['lvl201_true']:.2f} % (HMI shows frozen {s['LVL201'] / 10:.1f} %)")
    recover(rig, o, "lt_stuck", expect_state=(1, 2, 3, 4, 5))
    o.measurements.update({"norise_detect_s": round(d, 2) if d else None, "transfer_at_s": t_tr})
    oracles(rig, o)


def s14_lt201_stuck_lshh(rig: Rig, o: Outcome) -> None:
    r = rig.hmi.setpoints(75, 90)
    o.check("REQ-06", "setpoints 75/90 % accepted", r == 1, r)
    start_transfer(rig, o)
    rig.station.inject("lt_stuck", "LT201")
    t_lshh = rig.wait_for(lambda s: not s["INPUTS"] & 0x10, 15)
    t_stop = rig.wait_for(lambda s: not s["pump_running"], 3)
    t_trip = wait_trip(rig, "LT201_LSHH_DISAGREE", 5)
    s = rig.status()
    o.check("REQ-08", "independent LSHH-201 stops the pump through IL3 although LT-201 is frozen",
            t_lshh is not None and t_stop is not None and t_stop - t_lshh <= 0.5,
            f"LSHH at {t_lshh} s, pump off at {t_stop} s" if t_lshh and t_stop else "no")
    o.check("REQ-12", "LT-201 / LSHH disagreement trips the unit after 2 s",
            t_trip is not None and t_lshh is not None and 1.8 <= t_trip - t_lshh <= 2.8,
            f"{t_trip - t_lshh:.2f} s after LSHH" if t_trip and t_lshh else "no trip")
    o.check("REQ-08", "real T-201 peak stays below 100 % (no overflow)", s["spilled_l"] == 0,
            f"peak {max(r['lvl201_true'] for r in rig.rows):.2f} %")
    rig.hold(1.5)                      # keep recording so the timeline shows the latched trip
    o.measurements["lshh_backup_peak_lvl201_pct"] = round(max(r["lvl201_true"] for r in rig.rows), 2)
    oracles(rig, o)


def s15_lt101_wire_break(rig: Rig, o: Outcome) -> None:
    start_transfer(rig, o)
    rig.hold(1.0)
    t_in = rig.now()
    rig.station.inject("lt_wire_break", "LT101")
    t_trip = wait_trip(rig, "LT101_FAULT", 2)
    o.check("REQ-12", "LT-101 loop break (0 mA < 3.6 mA) trips LT101_FAULT within 0.5 s",
            t_trip is not None and t_trip - t_in <= 0.5, f"{t_trip - t_in:.2f} s" if t_trip else "no trip")
    safe_state_check(rig, o, "REQ-12", t_in)
    s = rig.status()
    o.check("REQ-12", "the HMI keeps the last good T-101 value instead of a false 0 %",
            abs(s["LVL101"] / 10 - s["lvl101_true"]) < 2.0,
            f"HMI {s['LVL101'] / 10:.1f} %, true {s['lvl101_true']:.1f} %")
    recover(rig, o, "lt_wire_break")
    o.measurements["lt_fault_detect_s"] = round(t_trip - t_in, 2) if t_trip else None
    oracles(rig, o)


def s16_lshh_wire_break(rig: Rig, o: Outcome) -> None:
    rig.hmi.command("AUTO")
    rig.hmi.command("START")
    rig.hold(1.0)
    t_in = rig.now()
    rig.station.inject("lshh_fail")
    t_w = rig.wait_for(lambda s: s["ALARMS"] & alarm_bit("T201_HIGH_HIGH") and s["INTERLOCKS"] & 0x04, 1)
    t_trip = wait_trip(rig, "LT201_LSHH_DISAGREE", 4)
    o.check("REQ-12", "broken LSHH wire reads as tripped (fail-safe NC contact): IL3 active at once",
            t_w is not None and t_w - t_in <= 0.5, f"{t_w - t_in:.2f} s" if t_w else "no")
    o.check("REQ-12", "disagreement with LT-201 (level 50 %) trips the unit after 2 s",
            t_trip is not None and 1.8 <= t_trip - t_in <= 2.8, f"{t_trip - t_in:.2f} s" if t_trip else "no trip")
    recover(rig, o, "lshh_fail", expect_state=(1,))
    oracles(rig, o)


def s17_pump_welded(rig: Rig, o: Outcome) -> None:
    rig.station.inject("pump_welded")
    start_transfer(rig, o)
    rig.hold(1.0)
    t_stop = rig.now()
    rig.hmi.command("STOP")
    t_trip = wait_trip(rig, "P101_FEEDBACK", 5)
    d = (t_trip - t_stop) if t_trip else None
    o.check("REQ-11", "welded contactor (feedback without command) trips P101_FEEDBACK about 2 s after STOP",
            d is not None and 1.9 <= d <= 2.8, f"{d:.2f} s" if d else "no trip")
    rig.hold(2.0)
    s = rig.status()
    o.check("REQ-11", "the trip closes XV-102: the still-running pump is isolated, no transfer, no overflow",
            not s["coils"]["XV102_OPEN"] and s["valve_pos"]["XV102"] == 0.0 and s["pump_running"],
            f"XV-102 pos {s['valve_pos']['XV102']:.2f}, pump running {int(s['pump_running'])} (LIMITATION L-4)")
    o.measurements["welded_detect_s"] = round(d, 2) if d else None
    oracles(rig, o)


def s18_hmi_comm_loss(rig: Rig, o: Outcome) -> None:
    start_transfer(rig, o)
    hb0 = rig.status()["PLC_HB"]
    t_lost = rig.now()
    hmi, rig.hmi = rig.hmi, None
    hmi.close()
    rig.mark("HMI connection lost")
    rig.hold(5.0)
    lost_rows = rows_between(rig, t_lost + 0.2, rig.now())
    kept = all(r["pump_running"] for r in lost_rows if r["lvl201_true"] < 79)
    o.check("REQ-15", "losing the HMI does not disturb the running sequence (pump kept transferring)",
            kept and len(lost_rows) > 30, f"{len(lost_rows)} samples without HMI")
    hmi.connect()
    rig.hmi = hmi
    rig.mark("HMI reconnected")
    s = rig.status()
    d_hb = (s["PLC_HB"] - hb0) % 65536
    o.check("REQ-15", "after reconnection the HMI reads live data again (PLC heartbeat advanced ~50/s)",
            d_hb > 200, f"heartbeat +{d_hb}")
    r = rig.hmi.command("STOP")
    o.check("REQ-15", "commands work again after reconnection (STOP accepted)", r == 1, r)
    oracles(rig, o)


SCENARIOS: list[tuple[str, str, Callable, PlantParams]] = [
    ("S01_auto_cycle", "Automatic cycle, refill, consumer, orderly stop", s01_auto_cycle,
     PlantParams(demand_lps=0.8)),
    ("S02_manual_high_level", "Manual mode, IL2 and T-201 overflow interlock IL3", s02_manual_overflow,
     PlantParams(t201_init_pct=85.0)),
    ("S03_manual_low_level", "Manual mode, dry-run interlock IL1", s03_manual_dry_run,
     PlantParams(t101_init_pct=16.0, t201_init_pct=30.0)),
    ("S04_auto_low_level", "T-101 low level in AUTO with refill valve failed closed", s04_auto_low_level,
     PlantParams(t101_init_pct=30.0)),
    ("S05_operator_commands", "Conflicting and invalid operator commands", s05_operator_commands, PlantParams()),
    ("S06_estop", "Emergency stop during transfer, latched trip, recovery", s06_estop, PlantParams()),
    ("S07_comm_loss_io", "PLC to remote I/O communication loss and return", s07_comm_loss, PlantParams()),
    ("S08_restart", "Controller power loss and restart", s08_restart, PlantParams()),
    ("S09_pump_no_start", "Pump fails to start (no run feedback)", s09_pump_no_start, PlantParams()),
    ("S10_pump_overload", "Pump thermal overload during transfer", s10_pump_overload, PlantParams()),
    ("S11_xv102_stuck_closed", "Transfer valve fails to open", s11_xv102_stuck, PlantParams()),
    ("S12_xv201_stuck_closed", "Consumer valve fails to open (warning)", s12_xv201_stuck,
     PlantParams(t201_init_pct=50.0)),
    ("S13_lt201_stuck", "T-201 transmitter frozen during transfer", s13_lt201_stuck, PlantParams()),
    ("S14_lt201_stuck_lshh", "Frozen transmitter near the top: independent switch backup", s14_lt201_stuck_lshh,
     PlantParams(t201_init_pct=72.0)),
    ("S15_lt101_wire_break", "T-101 transmitter loop broken", s15_lt101_wire_break, PlantParams()),
    ("S16_lshh_wire_break", "High-high switch wire broken", s16_lshh_wire_break, PlantParams(t201_init_pct=50.0)),
    ("S17_pump_welded", "Pump contactor welded (detection and its limit)", s17_pump_welded, PlantParams()),
    ("S18_hmi_comm_loss", "HMI connection lost during transfer", s18_hmi_comm_loss, PlantParams()),
]


def run_scenario(name: str, title: str, fn: Callable, params: PlantParams, out_dir: Path,
                 **kwargs) -> Outcome:
    o = Outcome(name, title)
    t0 = time.monotonic()
    rig = Rig(name, out_dir, params)
    try:
        rig.start()
        rig.hold(2.5)                     # comm watchdog armed, first polls done
        fn(rig, o, **kwargs)
    except Exception as e:                # noqa: BLE001 - recorded as a failed scenario
        import traceback
        o.error = f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=4)}"
    finally:
        try:
            rig.capture_stop()
            rig.stop()
        except Exception as e:            # noqa: BLE001
            o.error = o.error or f"teardown: {e}"
    o.duration_s = round(time.monotonic() - t0, 1)
    return o
