"""Sensitivity studies: theory functions and fast sanity checks of each study.

Full runs: python3 -m sil sensitivity."""
import math

import pytest

from sil import sensitivity as s


def test_rate_alarm_probability_formula():
    # sigma_T = 1 K -> difference std sqrt(2) K -> p = P(|N(0, 2)| > 5) = erfc(5 / 2)
    assert s.rate_alarm_probability(0.010) == pytest.approx(math.erfc(2.5))
    assert s.rate_alarm_probability(0.002) < 1e-30
    assert s.rate_alarm_probability(0.020) > s.rate_alarm_probability(0.010)


def test_noise_false_alarm_simulation_agrees_with_theory():
    row = s.noise_false_alarm(levels_mv=(15.0,), seeds=20, cap_s=300.0)[0]
    assert row["runs_without_alarm"] == 0
    assert abs(row["sim_mean_s"] - row["theory_mean_s"]) < 3.0 * row["sim_sem_s"]


def test_numerical_study_default_solver_is_converged():
    rows = {(r["solver"], r["dt_ms"]): r for r in s.numerical_study()}
    assert rows[("exact", 10)]["max_abs_dT_block_k"] < 1e-9
    assert rows[("rk4", 10)]["max_abs_dT_block_k"] < 1e-8
    assert rows[("exact", 10)]["same_adc_codes"] and rows[("rk4", 10)]["same_adc_codes"]
    assert rows[("euler", 100)]["max_abs_dT_block_k"] > rows[("euler", 10)]["max_abs_dT_block_k"] > 0


def test_oat_directions_are_physical():
    rows = {(r["parameter"], r["factor"]): r for r in s.oat()}
    # more supply power: faster rise; more loss resistance (higher plant gain): smaller disturbance peak
    rise = {k: rows[k]["rise_s"] for k in [("supply voltage", 1.1), ("nominal", 1.0), ("supply voltage", 0.9)]}
    assert rise[("supply voltage", 1.1)] < rise[("nominal", 1.0)] < rise[("supply voltage", 0.9)]
    assert rows[("loss resistance R_ba", 1.2)]["dist_peak_k"] < rows[("loss resistance R_ba", 0.8)]["dist_peak_k"]
    assert all(r["faults"] == 0 for r in rows.values())


def test_adc_resolution_reduces_duty_ripple():
    rows = s.adc_resolution(bits=(8, 10, 12))
    stds = [r["duty_std"] for r in rows]
    assert stds[0] > stds[1] > stds[2]
    assert rows[0]["lsb_c"] == pytest.approx(3.3 / 255 / 0.010)


def test_monte_carlo_is_deterministic():
    a, b = s.monte_carlo(3), s.monte_carlo(3)
    assert a == b
    assert {"meets_req", "settling_s", "calibration_error_k"} <= set(a[0])
