"""Sensitivity and robustness studies (all deterministic: fixed seeds).

numerical_study   solver x plant step for the step-response scenario, against exact ZOH at 1 ms
oat               one-at-a-time parameter variation (tornado data)
gain_scan         controller gains kp, ki scaled together (empirical robustness margin)
adc_resolution    ADC bits vs steady-state limit cycle and duty ripple
noise_false_alarm time to the first false RATE fault vs noise level, simulation vs Gaussian theory
monte_carlo       random plant/sensor parameters, pass rate against the P2 closed-loop requirement
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from . import metrics as m
from . import tcu_ffi as f
from .harness import Scenario, ambient, cmd, run, supply
from .io_models import SensorParams
from .plant import ThermalParams
from .scenarios import CATALOGUE

STEP = CATALOGUE["step_response"][0]
DIST = CATALOGUE["disturbance_ambient"][0]


def step_and_dist_metrics(sc_step: Scenario, sc_dist: Scenario, target: float = 45.0) -> dict:
    a = run(sc_step)
    s = m.step_metrics(a["t_s"], a["block_c"], a["duty_cmd"], target, 1.0, sc_step.duration_s)
    b = run(sc_dist)
    t, y = b["t_s"], b["block_c"]
    return {"overshoot_k": s.overshoot_k, "rise_s": s.rise_time_s, "settling_s": s.settling_time_s,
            "steady_error_k": s.steady_error_k, "dist_peak_k": m.peak_deviation(t, y, target, 300.0),
            "dist_recovery_s": m.settling_time(t, y, target, 300.0),
            "faults": int(a["faults_latched"].any() or b["faults_latched"].any())}


# ---- numerical method --------------------------------------------------------------------------------
def numerical_study() -> list[dict]:
    ref = run(replace(STEP, solver="exact", plant_dt_ms=1))
    rows = []
    for solver in ("euler", "rk4", "exact"):
        for dt in (1, 10, 100):
            tr = run(replace(STEP, solver=solver, plant_dt_ms=dt))
            s = m.step_metrics(tr["t_s"], tr["block_c"], tr["duty_cmd"], 45.0, 1.0, STEP.duration_s)
            rows.append({"solver": solver, "dt_ms": dt,
                         "max_abs_dT_block_k": float(np.max(np.abs(tr["block_c"] - ref["block_c"]))),
                         "settling_s": s.settling_time_s,
                         "same_adc_codes": bool(np.array_equal(tr["raw"], ref["raw"]))})
    return rows


# ---- one at a time -----------------------------------------------------------------------------------
OAT_FACTORS = {
    "heat capacity C_h + C_b": ("c", (0.8, 1.2)),
    "loss resistance R_ba": ("r_block_amb_k_per_w", (0.8, 1.2)),
    "contact resistance R_hb": ("r_heater_block_k_per_w", (0.5, 1.5)),
    "sensor time constant tau_s": ("tau_sensor_s", (0.5, 2.0)),
    "supply voltage": ("supply", (0.9, 1.1)),
}


def _with_param(sc: Scenario, key: str, factor: float) -> Scenario:
    th = sc.thermal
    if key == "c":
        th = th.scaled(c_heater_j_per_k=factor, c_block_j_per_k=factor)
        return replace(sc, thermal=th)
    if key == "supply":                      # supply set to factor x nominal from t = 0 (power ~ V^2)
        return replace(sc, events=(supply(0.0, factor * th.v_nominal),) + sc.events)
    return replace(sc, thermal=th.scaled(**{key: factor}))


def oat() -> list[dict]:
    base = step_and_dist_metrics(STEP, DIST)
    rows = [{"parameter": "nominal", "factor": 1.0, **base}]
    for label, (key, factors) in OAT_FACTORS.items():
        for fac in factors:
            rows.append({"parameter": label, "factor": fac,
                         **step_and_dist_metrics(_with_param(STEP, key, fac), _with_param(DIST, key, fac))})
    return rows


def gain_scan(factors=(0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0)) -> list[dict]:
    cfg = f.default_config()
    rows = []
    for g in factors:
        over = (("kp", cfg.kp * g), ("ki", cfg.ki * g))
        res = step_and_dist_metrics(replace(STEP, core_overrides=over), replace(DIST, core_overrides=over))
        tr = run(replace(STEP, core_overrides=over))
        w = tr["t_s"] >= 200.0
        rows.append({"gain_factor": g, **res, "duty_std_settled": float(np.std(tr["duty_cmd"][w])),
                     "block_pp_settled_k": float(np.ptp(tr["block_c"][w]))})
    return rows


# ---- ADC resolution ----------------------------------------------------------------------------------
def adc_resolution(bits=(8, 10, 12, 14, 16)) -> list[dict]:
    rows = []
    for b in bits:
        sc = replace(STEP, duration_s=1200.0, sensor=SensorParams(adc_bits=b))
        tr = run(sc)
        w = tr["t_s"] >= 600.0                 # well after settling: what remains is the quantisation limit cycle
        rows.append({"adc_bits": b, "lsb_c": sc.sensor.lsb_c, "block_pp_k": float(np.ptp(tr["block_c"][w])),
                     "block_mean_error_k": float(np.mean(tr["block_c"][w]) - 45.0),
                     "duty_std": float(np.std(tr["duty_cmd"][w])), "faults": int(tr["faults_latched"].any())})
    return rows


# ---- noise and false RATE alarms -------------------------------------------------------------------
def rate_alarm_probability(noise_rms_v: float, slope_v_per_c: float = 0.010, limit_c: float = 5.0) -> float:
    """P(|n_k - n_(k-1)| > limit) for white Gaussian noise of std sigma_T = noise/slope (quantisation ignored):
    the difference has std sqrt(2) sigma_T, so p = erfc(limit / (2 sigma_T))."""
    sigma_t = noise_rms_v / slope_v_per_c
    return math.erfc(limit_c / (2.0 * sigma_t))


def noise_false_alarm(levels_mv=(10.0, 12.0, 15.0, 20.0), seeds: int = 20, cap_s: float = 1800.0) -> list[dict]:
    rows = []
    for mv in levels_mv:
        times = []
        for seed in range(1, seeds + 1):
            sc = replace(STEP, duration_s=cap_s, seed=seed, sensor=SensorParams(noise_rms_v=mv / 1000.0))
            tr = run(sc)
            t_f = tr.first_fault(f.FAULT_RATE)
            times.append(t_f if t_f is not None else math.inf)
        finite = [t for t in times if math.isfinite(t)]
        p = rate_alarm_probability(mv / 1000.0)
        # each control step after the first valid pair is one Bernoulli trial; first pair at t = 0.2 s
        mean_sim = float(np.mean(finite)) if len(finite) == len(times) else math.nan
        rows.append({"noise_mv": mv, "noise_k": mv / 10.0, "p_per_sample": p, "theory_mean_s": 0.1 / p + 0.1,
                     "sim_mean_s": mean_sim, "sim_sem_s": float(np.std(finite, ddof=1) / math.sqrt(len(finite)))
                     if len(finite) > 1 else math.nan, "runs": seeds, "runs_without_alarm": len(times) - len(finite)})
    return rows


# ---- Monte Carlo -------------------------------------------------------------------------------------
def monte_carlo(n: int = 200, seed: int = 2027) -> list[dict]:
    rng = np.random.Generator(np.random.PCG64(seed))
    rows = []
    for i in range(n):
        kc = rng.uniform(0.8, 1.2)
        th = ThermalParams().scaled(c_heater_j_per_k=kc, c_block_j_per_k=kc,
                                    r_block_amb_k_per_w=rng.uniform(0.8, 1.2),
                                    r_heater_block_k_per_w=rng.uniform(0.5, 1.5))
        th = replace(th, tau_sensor_s=rng.uniform(1.0, 6.0))
        supply_v = rng.uniform(10.8, 13.2)
        sp = SensorParams(noise_rms_v=rng.uniform(0.0, 0.003), offset_error_v=rng.uniform(-0.010, 0.010),
                          gain_error=rng.uniform(-0.02, 0.02))
        # the loop regulates the MEASURED temperature, so the true block settles at T_eff, where the
        # sensor reads 45 degC; T_eff - 45 is a calibration error, assessed separately from loop performance
        t_eff = (45.0 - sp.offset_error_v / sp.slope_v_per_c) / (1.0 + sp.gain_error)
        common = {"thermal": th, "sensor": sp, "seed": 1000 + i}
        events = (supply(0.0, supply_v), cmd(1.0, "START"))
        a = run(Scenario("mc_step", "", STEP.duration_s, events, **common))
        b = run(Scenario("mc_dist", "", DIST.duration_s, events + (ambient(300.0, 35.0),), **common))
        s = m.step_metrics(a["t_s"], a["block_c"], a["duty_cmd"], t_eff, 1.0, STEP.duration_s)
        peak = m.peak_deviation(b["t_s"], b["block_c"], t_eff, 300.0)
        rec = m.settling_time(b["t_s"], b["block_c"], t_eff, 300.0)
        ok = (s.overshoot_k <= 0.5 and s.settling_time_s is not None and s.settling_time_s <= 120.0
              and peak <= 2.0 and rec is not None and rec <= 200.0)
        rows.append({"i": i, "c_factor": kc, "r_ba": th.r_block_amb_k_per_w, "r_hb": th.r_heater_block_k_per_w,
                     "tau_s": th.tau_sensor_s, "supply_v": supply_v, "noise_mv": sp.noise_rms_v * 1000,
                     "offset_mv": sp.offset_error_v * 1000, "gain_err_pct": sp.gain_error * 100,
                     "calibration_error_k": t_eff - 45.0, "overshoot_k": s.overshoot_k,
                     "settling_s": s.settling_time_s, "dist_peak_k": peak, "dist_recovery_s": rec,
                     "faults": int(a["faults_latched"].any() or b["faults_latched"].any()), "meets_req": int(ok)})
    return rows
