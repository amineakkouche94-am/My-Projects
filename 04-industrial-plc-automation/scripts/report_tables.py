#!/usr/bin/env python3
"""Generate the LaTeX tables and number macros of the report from results/ only.

Outputs (report/): generated_numbers.tex (one macro per quoted number), scenario_rows.tex (one row per
scenario, primary and repeat run), check_rows.tex (one longtable row per check), timing_rows.tex
(measured reaction times against the acceptance bounds of docs/verification-plan.md).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
REP = ROOT / "report"

# (scenario, measurement key, reaction, bound text, bound id), bounds from docs/verification-plan.md
TIMINGS = [
    ("S06_estop", "estop_to_pump_off_s", "E-stop removes pump power (hardwired chain)", r"$\le$ 0.25", "B-1"),
    ("S06_estop", "estop_to_plc_trip_s", "E-stop latched as PLC trip", r"$\le$ 0.5", "B-3"),
    ("S10_pump_overload", "overload_detect_s", "overload relay latched as trip", r"$\le$ 0.5", "B-3"),
    ("S15_lt101_wire_break", "lt_fault_detect_s", "LT-101 loop break latched as trip", r"$\le$ 0.5", "B-3"),
    ("S01_auto_cycle", "shutdown_gap_s", "pump stop to XV-102 close (first stop)", r"$\ge$ 0.8", "B-2"),
    ("S01_auto_cycle", "shutdown_gap2_s", "pump stop to XV-102 close (operator STOP)", r"$\ge$ 0.8", "B-2"),
    ("S07_comm_loss_io", "comm_loss_detect_s", "I/O link lost, PLC COMM trip", r"$\le$ 1.5", "B-4"),
    ("S07_comm_loss_io", "station_watchdog_s", "I/O link lost, station outputs off", r"$\le$ 1.5", "B-5"),
    ("S08_restart", "powerloss_to_pump_off_s", "controller killed, station outputs off", r"$\le$ 1.5", "B-5"),
    ("S09_pump_no_start", "pump_feedback_detect_s", "no pump run feedback, trip", "1.9 to 2.6", "B-6"),
    ("S17_pump_welded", "welded_detect_s", "feedback without command (welded), trip", "1.9 to 2.6", "B-6"),
    ("S11_xv102_stuck_closed", "xv102_detect_s", "XV-102 does not open, trip", "2.9 to 3.6", "B-7"),
    ("S13_lt201_stuck", "norise_detect_s", "LT-201 frozen, no-rise trip", "14.8 to 16.0", "B-8"),
]


def tex(s: str) -> str:
    rep = [("\\", r"\textbackslash{}"), ("->", r"$\to$"), ("<=", r"$\le$"), (">=", r"$\ge$"), ("_", r"\_"),
           ("%", r"\%"), ("&", r"\&"), ("#", r"\#"), ("~", r"$\sim$"), ("+/-", r"$\pm$")]
    for k, v in rep:
        s = s.replace(k, v)
    return s


def load(run: Path) -> dict:
    return json.loads((run / "scenario_summary.json").read_text())


def macro(name: str, value: object) -> str:
    return rf"\newcommand{{\N{name}}}{{{value}}}"


def main() -> None:
    a, b, c = load(RES), load(RES / "repeat_run"), load(RES / "final_code_run")
    ma = {o["name"]: o["measurements"] for o in a["outcomes"]}
    mb = {o["name"]: o["measurements"] for o in b["outcomes"]}
    ob = {o["name"]: o for o in b["outcomes"]}
    pcap = json.loads((RES / "evidence" / "modbus_decode.json").read_text())
    st, srv = pcap["by_server"]["5502"], pcap["by_server"]["5020"]
    pytest_n = re.search(r"(\d+) passed", (RES / "pytest.txt").read_text()).group(1)
    race = re.findall(r"gap ([0-9.]+) s .*?: (\d+)/(\d+) answered", (RES / "evidence" / "accept_race_repro.txt")
                      .read_text())
    env = json.loads((RES / "environment.json").read_text())
    oracle_ok = all(o["passed"] for o in a["outcomes"])
    spread = max(abs(ma[s][k] - mb[s][k]) for s, k, *_ in TIMINGS)

    nums = {
        "Scenarios": a["scenarios"], "ScenariosPassed": a["scenarios_passed"], "Checks": a["checks"],
        "ChecksPassed": a["checks_passed"], "RepScenariosPassed": b["scenarios_passed"],
        "RepChecksPassed": b["checks_passed"], "FinScenariosPassed": c["scenarios_passed"],
        "FinChecksPassed": c["checks_passed"], "Started": a["started"][:10], "RepStarted": b["started"][:10],
        "Tests": pytest_n, "Frames": pcap["frames"], "CapDur": pcap["duration_s"],
        "Unmatched": pcap["unmatched_responses"], "WireMs": pcap["estop_to_coils_off_ms"],
        "StMedian": st["response_ms"]["median"], "StMax": st["response_ms"]["max"], "StN": st["response_ms"]["n"],
        "SrvMedian": srv["response_ms"]["median"], "SrvN": srv["response_ms"]["n"],
        "PollEach": st["requests"]["Read Discrete Inputs"],
        "Commit": env["openplc_commit"], "CommitShort": env["openplc_commit"][:12], "Matiec": env["matiec"],
        "Pymodbus": env["pymodbus"], "Python": env["python"], "Spread": f"{spread:.2f}",
        "RaceNoGap": ", ".join(f"{r[1]}/{r[2]}" for r in race if float(r[0]) == 0.0),
        "RaceGap": ", ".join(f"{r[1]}/{r[2]}" for r in race if float(r[0]) > 0.0),
        "TotalDur": f"{sum(o['duration_s'] for o in a['outcomes']) / 60:.1f}",
    }
    meas = {
        "EstopPump": ma["S06_estop"]["estop_to_pump_off_s"], "EstopTrip": ma["S06_estop"]["estop_to_plc_trip_s"],
        "CommDetect": ma["S07_comm_loss_io"]["comm_loss_detect_s"],
        "StationWd": ma["S07_comm_loss_io"]["station_watchdog_s"],
        "PowerOff": ma["S08_restart"]["powerloss_to_pump_off_s"],
        "RestartTransfer": ma["S08_restart"]["restart_to_transfer_s"],
        "FbDetect": ma["S09_pump_no_start"]["pump_feedback_detect_s"],
        "OlDetect": f'{ma["S10_pump_overload"]["overload_detect_s"]:.2f}',
        "XvDetect": ma["S11_xv102_stuck_closed"]["xv102_detect_s"],
        "NoRise": ma["S13_lt201_stuck"]["norise_detect_s"],
        "LtDetect": f'{ma["S15_lt101_wire_break"]["lt_fault_detect_s"]:.2f}',
        "Welded": ma["S17_pump_welded"]["welded_detect_s"],
        "FillStop": ma["S01_auto_cycle"]["fill_stop_lvl201_pct"],
        "HmiErr": ma["S01_auto_cycle"]["hmi_level_max_err_pct"],
        "ScanRate": f'{ma["S01_auto_cycle"]["scan_rate_hz"]:.2f}',
        "TransferAt": ma["S01_auto_cycle"]["transfer_at_s"],
        "ILThree": ma["S02_manual_high_level"]["il3_stop_lvl201_pct"],
        "ILOne": ma["S03_manual_low_level"]["il1_stop_lvl101_pct"],
        "LowEnd": ma["S04_auto_low_level"]["low_end_lvl101_pct"],
        "LshhPeak": ma["S14_lt201_stuck_lshh"]["lshh_backup_peak_lvl201_pct"],
        "GapOne": f'{ma["S01_auto_cycle"]["shutdown_gap_s"]:.2f}',
        "GapTwo": f'{ma["S01_auto_cycle"]["shutdown_gap2_s"]:.2f}',
    }
    lines = ["% generated by scripts/report_tables.py from results/ -- do not edit"]
    lines += [macro(k, v) for k, v in {**nums, **meas}.items()]
    lines.append(macro("OracleOK", "yes" if oracle_ok else "NO"))
    (REP / "generated_numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    rows = []
    for o in a["outcomes"]:
        r = ob[o["name"]]
        res = "PASS" if o["passed"] else r"\textbf{FAIL}"
        rres = "PASS" if r["passed"] else r"\textbf{FAIL}"
        rows.append(rf"{tex(o['name'][:3])} & {tex(o['title'])} & {o['checks_passed']}/{o['checks']} & {res} & "
                    rf"{r['checks_passed']}/{r['checks']} {rres} & {o['duration_s']:.1f}\\")
    (REP / "scenario_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")

    rows = []
    for o in a["outcomes"]:
        out = json.loads((RES / "scenarios" / o["name"] / "outcome.json").read_text())
        for c in out["checks"]:
            res = "PASS" if c["passed"] else r"\textbf{FAIL}"
            cid = c["cid"].split(".")
            rows.append(rf"{tex(cid[0][:3])}.{cid[1]} & {c['req'][-2:]} & {tex(c['text'])} & "
                        rf"{tex(c['observed'])} & {res}\\")
    (REP / "check_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")

    rows = []
    for s, k, what, bound, bid in TIMINGS:
        rows.append(rf"{tex(s[:3])} & {what} & {bid} & {bound} & {ma[s][k]:.2f} & {mb[s][k]:.2f}\\")
    (REP / "timing_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("report tables written:", len(nums) + len(meas) + 1, "macros")


if __name__ == "__main__":
    main()
