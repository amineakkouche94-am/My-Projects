#!/usr/bin/env python3
"""Collect the headline numbers from results/ into report/generated_numbers.tex and results/headline.json.

Every number quoted in the README and the report comes from here, so the PDF QA can cross-check it."""
from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sil import metrics as m  # noqa: E402

RES = ROOT / "results"


def checks() -> dict[tuple[str, str], dict]:
    return {(r["scenario"], r["check"]): r for r in csv.DictReader(open(RES / "scenario_checks.csv"))}


def table(name):
    return list(csv.DictReader(open(RES / "sensitivity" / f"{name}.csv")))


def trace(name):
    with gzip.open(RES / "scenarios" / f"{name}.csv.gz", "rt") as fh:
        rows = list(csv.DictReader(fh))
    return {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}


def tex(s: str) -> str:
    rep = {"\\": r"\textbackslash{}", "_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#", "|": r"$|$",
           "->": r"$\to$", "+/-": r"$\pm$", "degC": r"°C", "<=": r"$\le$", ">=": r"$\ge$"}
    for k in ("\\", "->", "+/-", "<=", ">=", "_", "%", "&", "#", "|", "degC"):
        s = s.replace(k, rep[k])
    return s


def write_check_rows() -> None:
    """report/checks_rows.tex: one longtable row per check, from results/scenario_checks.csv."""
    rows = []
    for r in csv.DictReader(open(RES / "scenario_checks.csv")):
        if r["kind"] == "characterisation":
            res = r"\textit{reproduced}" if r["result"] == "PASS" else r"\textbf{changed}"
        else:
            res = "PASS" if r["result"] == "PASS" else rf"\textbf{{FAIL}} ({r['finding']})"
        val = "yes" if r["limit"] == "true" and r["value"] == "1.000" else r["value"]
        lim = "--" if r["limit"] == "true" else tex(r["limit"])
        scen = tex(r["scenario"]).replace(r"\_", r"\_\allowbreak{}")
        rows.append(rf"{r['req'][-2:]} & \texttt{{{scen}}} & {tex(r['check'])} & {val} & {lim} & {res}\\")
    (ROOT / "report" / "checks_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    c = checks()
    stats = json.loads((RES / "scenario_stats.json").read_text())
    v = lambda sc, chk: float(c[(sc, chk)]["value"])  # noqa: E731
    step = trace("step_response")
    sm = m.step_metrics(step["t_s"], step["block_c"], step["duty_cmd"], 45.0, 1.0, 300.0)
    num = {(r["solver"], r["dt_ms"]): float(r["max_abs_dT_block_k"]) for r in table("numerical_study")}
    mc = table("monte_carlo")
    mc_pass = sum(int(r["meets_req"]) for r in mc)
    settle = np.array([float(r["settling_s"]) for r in mc if r["settling_s"]])
    rba = np.array([float(r["r_ba"]) for r in mc if r["settling_s"]])
    cal = np.array([float(r["calibration_error_k"]) for r in mc])
    noise = {float(r["noise_mv"]): r for r in table("noise_false_alarm")}
    gain = {float(r["gain_factor"]): r for r in table("gain_scan")}
    adc = {int(r["adc_bits"]): r for r in table("adc_resolution")}
    pytest_txt = (RES / "pytest.txt").read_text() if (RES / "pytest.txt").exists() else ""
    tests = re.search(r"(\d+) passed", pytest_txt)
    h = {
        "Scenarios": stats["scenarios"], "Checks": stats["checks"], "ReqChecks": stats["requirement_checks"],
        "ReqPassed": stats["requirement_checks_passed"], "CharChecks": stats["characterisation_checks"],
        "KnownDev": stats["known_deviations"], "SimTime": f"{stats['simulated_time_s']:.0f}",
        "Tests": tests.group(1) if tests else "??",
        "StepOv": f"{sm.overshoot_k:.2f}", "StepRise": f"{sm.rise_time_s:.0f}",
        "StepSettle": f"{sm.settling_time_s:.0f}",
        "StepSse": f"{sm.steady_error_k:.2f}",
        "TrackA": f"{v('reference_tracking', 'settling 25 -> 45 degC (heating) [s]'):.0f}",
        "TrackB": f"{v('reference_tracking', 'settling 45 -> 55 degC (heating) [s]'):.0f}",
        "TrackC": f"{v('reference_tracking', 'settling 55 -> 40 degC (cooling) [s]'):.0f}",
        "TrackD": f"{v('reference_tracking', 'settling 40 -> 60 degC (heating) [s]'):.0f}",
        "TrackRmse": f"{v('reference_tracking', 'worst RMSE from 120 s after each step [K]'):.2f}",
        "AmbPeak": f"{v('disturbance_ambient', 'peak deviation [K]'):.2f}",
        "AmbRec": f"{v('disturbance_ambient', 'recovery to +/-0.5 K [s]'):.0f}",
        "SupPeak": f"{v('disturbance_supply', 'peak deviation [K]'):.2f}",
        "SupRec": f"{v('disturbance_supply', 'recovery to +/-0.5 K [s]'):.0f}",
        "SatTime": f"{v('saturation', 'time at 100 % duty [s]'):.0f}",
        "SatInteg": f"{v('saturation', 'max |integral| (anti-windup bound)'):.2f}",
        "LatOpen": f"{v('sensor_open', 'SENSOR_LOW detection latency [s]'):.1f}",
        "LatShort": f"{v('sensor_short', 'SENSOR_HIGH detection latency [s]'):.1f}",
        "LatStale": f"{v('sensor_dropout_persistent', 'STALE detection latency [s]'):.1f}",
        "LatSpike": f"{v('sensor_spike', 'RATE detection latency [s]'):.1f}",
        "LatStuck": f"{v('sensor_stuck_heating', 'NO_RESPONSE detection latency [s]'):.1f}",
        "LatHeaterOpen": f"{v('heater_open', 'NO_RESPONSE detection latency [s]'):.1f}",
        "StuckOnMax": f"{v('heater_stuck_on', 'true block max (hardware cut-out needed) [degC]'):.1f}",
        "StuckRegDrift": f"{v('sensor_stuck_regulating', 'true temperature drift with ambient -10 K [K]'):.1f}",
        "NoiseRmse": f"{v('noise_2mV', 'RMSE settled window [K]'):.3f}",
        "Resettle": f"{v('reset_recovery', 're-settling after restart [s]'):.0f}",
        "EulerErr": f"{num[('euler', '10')] * 1000:.1f}", "RkErr": f"{num[('rk4', '10')]:.0e}",
        "ExactErr": f"{num[('exact', '10')]:.0e}",
        "McN": len(mc), "McPass": mc_pass, "McPct": f"{100 * mc_pass / len(mc):.0f}",
        "McSettleMax": f"{settle.max():.0f}", "McCorr": f"{np.corrcoef(rba, settle)[0, 1]:.2f}",
        "McCalMax": f"{np.max(np.abs(cal)):.1f}",
        "NoiseTenTheory": f"{float(noise[10.0]['theory_mean_s']):.0f}",
        "NoiseTenSim": f"{float(noise[10.0]['sim_mean_s']):.0f}",
        "NoiseTenSem": f"{float(noise[10.0]['sim_sem_s']):.0f}",
        "GainFourOv": f"{float(gain[4.0]['overshoot_k']):.3f}", "GainEightOv": f"{float(gain[8.0]['overshoot_k']):.2f}",
        "GainSixteenStd": f"{float(gain[16.0]['duty_std_settled']):.2f}",
        "AdcEightStd": f"{float(adc[8]['duty_std']):.3f}", "AdcTwelveStd": f"{float(adc[12]['duty_std']):.4f}",
    }
    (RES / "headline.json").write_text(json.dumps(h, indent=2) + "\n", encoding="utf-8")
    lines = ["% generated by scripts/compute_numbers.py from results/ -- do not edit"]
    lines += [f"\\newcommand{{\\N{k}}}{{{val}}}" for k, val in h.items()]
    (ROOT / "report" / "generated_numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_check_rows()
    print(json.dumps(h))


if __name__ == "__main__":
    main()
