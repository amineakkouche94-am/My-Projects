"""Run the virtual commissioning scenarios against the OpenPLC runtime and write the evidence.

    python3 scripts/run_scenarios.py                 # build the PLC program, run all 18 scenarios
    python3 scripts/run_scenarios.py --no-build S06 S07

Writes results/scenarios/<name>/ (timeline.csv, io_station.csv, events.json, runtime.log, outcome.json),
results/scenario_summary.{json,md}, results/environment.json and, from S06, a packet capture of the Modbus
traffic around the emergency stop (results/evidence/modbus_estop.pcap + decoded summary).
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import pcap_modbus  # noqa: E402
from tools.runtime import build, runtime_available, runtime_version  # noqa: E402
from tools.scenarios import SCENARIOS, run_scenario  # noqa: E402

RESULTS = ROOT / "results"


def environment() -> dict:
    import pymodbus
    env = {"python": platform.python_version(), "platform": platform.platform(terse=True),
           "pymodbus": pymodbus.__version__, **runtime_version(),
           "plc_task_interval_ms": 20, "modbus_poll_ms": 100, "station_tick_ms": 100}
    return env


def write_summary(outcomes: list, started: str) -> None:
    n_checks = sum(len(o.checks) for o in outcomes)
    n_pass = sum(c.passed for o in outcomes for c in o.checks)
    summary = {"started": started, "scenarios": len(outcomes), "scenarios_passed": sum(o.passed for o in outcomes),
               "checks": n_checks, "checks_passed": n_pass,
               "outcomes": [{"name": o.name, "title": o.title, "passed": o.passed, "duration_s": o.duration_s,
                             "checks": len(o.checks), "checks_passed": sum(c.passed for c in o.checks),
                             "measurements": o.measurements, "error": o.error} for o in outcomes]}
    (RESULTS / "scenario_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    lines = ["# Virtual commissioning results", "",
             f"Run started {started}. OpenPLC v3 runtime + simulated remote I/O station + HMI-side Modbus client, "
             "all real time on one host.", "",
             f"**{summary['scenarios_passed']}/{len(outcomes)} scenarios passed, {n_pass}/{n_checks} checks passed.**",
             "", "| Scenario | Title | Checks | Result | Duration (s) |", "|---|---|---|---|---|"]
    for o in outcomes:
        lines.append(f"| {o.name} | {o.title} | {sum(c.passed for c in o.checks)}/{len(o.checks)} | "
                     f"{'PASS' if o.passed else 'FAIL'} | {o.duration_s} |")
    lines += ["", "## Checks", "", "| ID | Req. | Check | Observed | Result |", "|---|---|---|---|---|"]
    for o in outcomes:
        for c in o.checks:
            lines.append(f"| {c.cid} | {c.req} | {c.text} | {c.observed} | {'PASS' if c.passed else 'FAIL'} |")
        if o.error:
            lines.append(f"| {o.name} | - | scenario error | `{o.error.splitlines()[0]}` | FAIL |")
    (RESULTS / "scenario_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("only", nargs="*", help="scenario name prefixes, e.g. S06")
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--out", type=Path, default=None, help="results directory (default: results/)")
    a = ap.parse_args()
    global RESULTS
    if a.out:
        RESULTS = a.out.resolve()
        RESULTS.mkdir(parents=True, exist_ok=True)
    if not runtime_available():
        print("OpenPLC runtime not found: run tools/build_openplc.sh or set OPENPLC_DIR")
        return 2
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    if not a.no_build:
        print("building plc/tt100.st with OpenPLC (MatIEC + g++) ...", flush=True)
        build(log=RESULTS / "build" / "openplc_build.log")
    (RESULTS / "environment.json").write_text(json.dumps(environment(), indent=1), encoding="utf-8")
    selected = [s for s in SCENARIOS if not a.only or any(s[0].startswith(p) for p in a.only)]
    outcomes = []
    for name, title, fn, params in selected:
        kwargs = {}
        if name.startswith("S06"):
            kwargs["pcap"] = RESULTS / "evidence" / "modbus_estop.pcap"
        print(f"{name:28s} ...", end=" ", flush=True)
        o = run_scenario(name, title, fn, params, RESULTS / "scenarios", **kwargs)
        (RESULTS / "scenarios" / name / "outcome.json").write_text(json.dumps(asdict(o), indent=1), encoding="utf-8")
        print(f"{'PASS' if o.passed else 'FAIL'} {sum(c.passed for c in o.checks)}/{len(o.checks)} "
              f"({o.duration_s} s)", flush=True)
        for c in o.checks:
            if not c.passed:
                print(f"    FAIL {c.cid} {c.text}: {c.observed}")
        if o.error:
            print("    ERROR", o.error)
        outcomes.append(o)
    if not a.only:
        write_summary(outcomes, started)
    pcap = RESULTS / "evidence" / "modbus_estop.pcap"
    if pcap.exists() and any(n.startswith("S06") for n, *_ in selected):
        pcap_modbus.write_report(pcap, RESULTS / "evidence")
    return 0 if all(o.passed for o in outcomes) else 1


if __name__ == "__main__":
    sys.exit(main())
