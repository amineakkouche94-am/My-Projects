#!/usr/bin/env python3
"""Scenario summary from the QEMU captures in results/qemu: state sequences, fault detection latency,
step-response metrics (definitions in tools/metrics.py) and the SUMMARY counters of each run.
Writes results/scenario_summary.csv, results/scenario_summary.md and report/generated_metrics.tex."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import metrics  # noqa: E402
import tcu_log  # noqa: E402

QDIR = ROOT / "results" / "qemu"
# fault injection time [ms] of each scenario, as scripted in app/scenarios.c
INJECTION = {"sensor_open": 150000, "sensor_short": 30000, "sensor_stale": 30000, "sensor_stuck": 2500,
             "heater_open": 2000, "heater_stuck_on": 100000}
SCENARIOS = ["nominal", "disturbance", "sensor_open", "sensor_short", "sensor_stuck", "sensor_stale",
             "heater_stuck_on", "heater_open", "warning_recover", "protocol"]


def load(name):
    log = tcu_log.parse_stream((QDIR / f"{name}.uart.txt").read_text(newline=""))
    summary = tcu_log.parse_summary((QDIR / f"{name}.semihost.txt").read_text())
    return log, summary


def step_metrics(log, t0_ms, t1_ms, y0, r):
    rows = log.telemetry_between(t0_ms, t1_ms)
    t = [(x.t_ms - t0_ms) / 1000.0 for x in rows]
    y = [x.temp_filt_c for x in rows]
    return {"overshoot_K": metrics.overshoot(y, y0, r), "rise_s": metrics.rise_time(t, y, y0, r),
            "settle_s": metrics.settling_time(t, y, r, 0.5), "final_error_K": abs(y[-1] - r)}


def main():
    rows, tex = [], []
    for name in SCENARIOS:
        log, s = load(name)
        faults = log.events_of("FAULT")
        first = faults[0] if faults else None
        latency = (first.t_ms - INJECTION[name]) / 1000.0 if first and name in INJECTION else None
        rows.append({
            "scenario": name, "states": " > ".join(log.state_sequence()),
            "first_fault": "+".join(tcu_log.fault_names(int(first.args[0], 16))) if first else "none",
            "fault_t_s": first.t_ms / 1000.0 if first else "", "latency_s": "" if latency is None else f"{latency:.1f}",
            "temp_max_true_C": int(s["temp_max_cC"]) / 100.0, "frames": s["frames"], "overruns": s["overruns"],
            "stack_used_B": s["stack_used"]})
    nominal, _ = load("nominal")
    disturbance, _ = load("disturbance")
    m45 = step_metrics(nominal, 1000, 250000, 25.0, 45.0)
    m55 = step_metrics(nominal, 250000, 450000, 45.0, 55.0)
    drows = disturbance.telemetry_between(250000, 500000)
    dt = [(x.t_ms - 250000) / 1000.0 for x in drows]
    dy = [x.temp_filt_c for x in drows]
    dist = {"peak_K": metrics.peak_deviation(dy, 45.0), "settle_s": metrics.settling_time(dt, dy, 45.0, 0.5)}

    out = ROOT / "results"
    with open(out / "scenario_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    md = ["# Scenario summary (QEMU netduinoplus2 runs, simulated plant)", "",
          "Source: `results/qemu/*.uart.txt` and `*.semihost.txt`, produced by `make test`; computed by "
          "`scripts/compute_metrics.py`. Latency = first FAULT event "
          "time minus the scripted injection time (control period 100 ms).", "",
          "| Scenario | State sequence | First fault | t [s] | Latency [s] | True T max [degC] | Frames | Overruns | Stack [B] |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['scenario']} | {r['states']} | {r['first_fault']} | {r['fault_t_s']} | {r['latency_s']} | "
                  f"{r['temp_max_true_C']:.2f} | {r['frames']} | {r['overruns']} | {r['stack_used_B']} |")
    md += ["", "## Step and disturbance metrics (filtered temperature, 1 s telemetry resolution)", "",
           "| Segment | Overshoot [K] | Rise 10-90 % [s] | Settling +/-0.5 K [s] | Final error [K] |", "|---|---|---|---|---|",
           f"| 25 -> 45 degC | {m45['overshoot_K']:.2f} | {m45['rise_s']:.0f} | {m45['settle_s']:.0f} | {m45['final_error_K']:.2f} |",
           f"| 45 -> 55 degC | {m55['overshoot_K']:.2f} | {m55['rise_s']:.0f} | {m55['settle_s']:.0f} | {m55['final_error_K']:.2f} |",
           "", f"Ambient +10 K at 250 s: peak deviation {dist['peak_K']:.2f} K, back within +/-0.5 K after "
           f"{dist['settle_s']:.0f} s.", ""]
    (out / "scenario_summary.md").write_text("\n".join(md))

    def num(v, fmt):
        return format(v, fmt)
    tex += [f"\\newcommand{{\\OvA}}{{{num(m45['overshoot_K'], '.2f')}}}",
            f"\\newcommand{{\\RiseA}}{{{num(m45['rise_s'], '.0f')}}}",
            f"\\newcommand{{\\SettleA}}{{{num(m45['settle_s'], '.0f')}}}",
            f"\\newcommand{{\\OvB}}{{{num(m55['overshoot_K'], '.2f')}}}",
            f"\\newcommand{{\\RiseB}}{{{num(m55['rise_s'], '.0f')}}}",
            f"\\newcommand{{\\SettleB}}{{{num(m55['settle_s'], '.0f')}}}",
            f"\\newcommand{{\\DistPeak}}{{{num(dist['peak_K'], '.2f')}}}",
            f"\\newcommand{{\\DistSettle}}{{{num(dist['settle_s'], '.0f')}}}"]
    lines = []
    for r in rows:
        name = r["scenario"].replace("_", "\\_")
        states = r["states"].replace(" > ", " $\\to$ ")
        fault = r["first_fault"].replace("_", "\\_")
        latency = r["latency_s"] or "--"
        lines.append(f"{name} & {states} & {fault} & {latency} & {r['temp_max_true_C']:.1f} \\\\")
    (ROOT / "report").mkdir(exist_ok=True)
    (ROOT / "report" / "generated_metrics.tex").write_text("\n".join(tex) + "\n")
    (ROOT / "report" / "scenario_rows.tex").write_text("\n".join(lines) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
