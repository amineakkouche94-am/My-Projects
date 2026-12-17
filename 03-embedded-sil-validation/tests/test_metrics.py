"""Metric code checked on signals with known answers."""
import math

import numpy as np
import pytest

from sil import metrics as m

TAU = 20.0


def first_order(dt=0.1, t_end=200.0, d=10.0):
    t = np.arange(0.0, t_end + dt / 2, dt)
    return t, 25.0 + d * (1.0 - np.exp(-t / TAU))


def second_order(zeta=0.3, wn=0.2, dt=0.01, t_end=200.0):
    t = np.arange(0.0, t_end + dt / 2, dt)
    wd = wn * math.sqrt(1 - zeta ** 2)
    y = 1.0 - np.exp(-zeta * wn * t) * (np.cos(wd * t) + zeta / math.sqrt(1 - zeta ** 2) * np.sin(wd * t))
    return t, y


def test_first_order_rise_time_is_tau_ln9():
    t, y = first_order()
    assert m.rise_time(t, y, 35.0, 0.0) == pytest.approx(TAU * math.log(9.0), abs=2e-3)


def test_first_order_settling_time_is_tau_ln_d_over_band():
    t, y = first_order()
    assert m.settling_time(t, y, 35.0, 0.0, band=0.5) == pytest.approx(TAU * math.log(10.0 / 0.5), abs=2e-3)


def test_first_order_has_no_overshoot_and_vanishing_error():
    t, y = first_order(t_end=400.0)
    assert m.overshoot(t, y, 35.0, 0.0) == (0.0, 0.0)
    assert abs(m.steady_error(t, y, 35.0, 0.0, window=30.0)) < 1e-6


def test_second_order_overshoot_matches_formula():
    zeta = 0.3
    t, y = second_order(zeta)
    expected = math.exp(-zeta * math.pi / math.sqrt(1 - zeta ** 2))
    ov, pct = m.overshoot(t, y, 1.0, 0.0)
    assert ov == pytest.approx(expected, rel=1e-4)
    assert pct == pytest.approx(100 * expected, rel=1e-4)


def test_negative_step_is_handled_symmetrically():
    t, y = first_order(d=-10.0)
    assert m.rise_time(t, y, 15.0, 0.0) == pytest.approx(TAU * math.log(9.0), abs=2e-3)
    assert m.settling_time(t, y, 15.0, 0.0) == pytest.approx(TAU * math.log(20.0), abs=2e-3)
    assert m.overshoot(t, y, 15.0, 0.0)[0] == 0.0


def test_not_settled_returns_none_and_already_settled_returns_zero():
    t, y = first_order(t_end=30.0)
    assert m.settling_time(t, y, 35.0, 0.0) is None
    flat = np.full_like(t, 35.2)
    assert m.settling_time(t, flat, 35.0, 0.0) == 0.0
    assert m.rise_time(t, flat, 35.2, 0.0) is None              # zero step size


def test_rmse_iae_of_sine_and_constant():
    t = np.linspace(0.0, 100.0, 100001)                       # 10 full periods
    e = 2.0 * np.sin(2 * math.pi * t / 10.0)
    assert m.rmse(t, e, 0.0, 0.0) == pytest.approx(2.0 / math.sqrt(2.0), rel=1e-6)
    assert m.iae(t, e, 0.0, 0.0) == pytest.approx(2.0 * 2.0 / math.pi * 100.0, rel=1e-6)
    assert m.rmse(t, np.full_like(t, 44.0), 45.0, 0.0) == pytest.approx(1.0)


def test_rmse_with_time_varying_reference():
    t = np.linspace(0.0, 10.0, 1001)
    r = np.where(t < 5.0, 40.0, 50.0)
    assert m.rmse(t, r + 0.3, r, 0.0) == pytest.approx(0.3)


def test_effort_energy_total_variation():
    t = np.linspace(0.0, 100.0, 1001)
    u = np.where(t < 50.0, 1.0, 0.25)
    assert m.integral(t, u, 0.0) == pytest.approx(50.0 + 12.5, abs=0.05)
    assert m.integral(t, 30.0 * u, 0.0) == pytest.approx(30.0 * 62.5, abs=1.5)
    assert m.total_variation(t, u, 0.0) == pytest.approx(0.75)


def test_non_uniform_sampling_gives_same_crossings():
    t, y = first_order(dt=0.05)
    rng = np.random.Generator(np.random.PCG64(3))
    keep = np.sort(np.concatenate(([0], rng.choice(np.arange(1, t.size), size=t.size // 3, replace=False))))
    assert m.rise_time(t[keep], y[keep], 35.0, 0.0) == pytest.approx(TAU * math.log(9.0), abs=0.02)


def test_peak_deviation_and_detection_latency_for_every_fault_bit():
    t = np.arange(0.0, 10.0, 0.1)
    y = 45.0 + np.where((t > 3) & (t < 4), 1.5, 0.0)
    assert m.peak_deviation(t, y, 45.0, 0.0) == pytest.approx(1.5)
    for bit in (1, 2, 4, 8, 16, 32):                         # regression: bits above 1 once returned None
        f = np.where(t >= 5.25, bit, 0)
        assert m.detection_latency(t, f, bit, 5.0) == pytest.approx(0.3)
        assert m.detection_latency(t, f, bit << 1 if bit < 32 else 1, 5.0) is None


def test_segment_validation():
    t = np.array([0.0, 1.0, 1.0, 2.0])
    with pytest.raises(ValueError):
        m.overshoot(t, t, 1.0, 0.0)
    with pytest.raises(ValueError):
        m.overshoot(np.arange(5.0), np.arange(4.0), 1.0, 0.0)
    with pytest.raises(ValueError):
        m.overshoot(np.arange(5.0), np.arange(5.0), 1.0, 4.0)


def test_step_metrics_bundle():
    t, y = first_order(t_end=300.0)
    u = np.exp(-t / TAU)
    s = m.step_metrics(t, y, u, 35.0, 0.0, 300.0)
    assert s.settling_time_s == pytest.approx(TAU * math.log(20.0), abs=2e-3)
    assert s.effort_s == pytest.approx(TAU, rel=1e-3)
    assert set(s.as_dict()) >= {"overshoot_k", "rise_time_s", "rmse_k", "total_variation"}
