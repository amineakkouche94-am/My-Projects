"""Metric definitions checked on synthetic signals with known answers."""
from __future__ import annotations

import math

import pytest

import metrics

T = [0.1 * k for k in range(0, 3001)]  # 300 s at 10 Hz


def first_order(tau, y0=25.0, r=45.0):
    return [r + (y0 - r) * math.exp(-t / tau) for t in T]


def test_first_order_rise_time_is_2_197_tau():
    y = first_order(20.0)
    assert metrics.rise_time(T, y, 25.0, 45.0) == pytest.approx(20.0 * math.log(9), abs=0.1)
    assert metrics.overshoot(y, 25.0, 45.0) == 0.0


def test_first_order_settling_time():
    y = first_order(20.0)  # |e| = 20 exp(-t/20) <= 0.5  ->  t >= 20 ln 40 = 73.8 s
    assert metrics.settling_time(T, y, 45.0, 0.5) == pytest.approx(20.0 * math.log(40), abs=0.1)


def test_underdamped_overshoot():
    zeta, wn = 0.5, 0.1
    wd = wn * math.sqrt(1 - zeta ** 2)
    y = [45.0 - 20.0 * math.exp(-zeta * wn * t) * (math.cos(wd * t) + zeta / math.sqrt(1 - zeta ** 2) * math.sin(wd * t))
         for t in T]
    expected = 20.0 * math.exp(-zeta * math.pi / math.sqrt(1 - zeta ** 2))  # 16.3 % of the step
    assert metrics.overshoot(y, 25.0, 45.0) == pytest.approx(expected, rel=1e-3)


def test_downward_step_and_no_settling():
    y = first_order(20.0, y0=55.0, r=45.0)
    assert metrics.rise_time(T, y, 55.0, 45.0) == pytest.approx(20.0 * math.log(9), abs=0.1)
    assert metrics.settling_time(T[:100], y[:100], 45.0, 0.5) is None
    assert metrics.settling_time(T, [45.0] * len(T), 45.0, 0.5) == 0.0
    assert metrics.peak_deviation([44.0, 46.5, 45.0], 45.0) == 1.5
