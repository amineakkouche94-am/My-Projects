"""Performance metrics with explicit definitions (docs/metrics.md gives the same definitions with examples).

All functions take sample times ``t`` (s, strictly increasing, not necessarily uniform) and a signal ``y``.
A *segment* starts at the step instant ``t0`` and ends at ``t1`` (exclusive of samples after t1).
Crossing times are linearly interpolated between samples, so results do not depend on the sampling grid
more than the interpolation error.

Definitions (step from y0 = y(t0) towards the reference r, step size d = r - y0):
  overshoot_k      max(0, max_{t0<=t<=t1} sign(d) * (y - r))                                  [K]
  overshoot_pct    100 * overshoot_k / |d|                                                      [%]
  rise_time        t(first crossing of y0 + 0.9 d) - t(first crossing of y0 + 0.1 d)          [s]
  settling_time    time from t0 until |y - r| <= band for every later sample of the segment;
                   the instant is the interpolated crossing where y last enters the band;
                   None if the last sample is outside the band                                  [s]
  steady_error     mean of (r - y) over the last ``window`` seconds of the segment              [K]
  rmse             sqrt( (1/T) * integral (r - y)^2 dt ) over the segment (trapezoidal rule)    [K]
  iae              integral |r - y| dt (trapezoidal rule)                                       [K s]
  effort           integral u dt  (u = duty 0..1)                                               [s]
  energy           integral P dt                                                                [J]
  total_variation  sum |u_k - u_(k-1)| over the segment (actuator activity)                     [-]
  peak_deviation   max |y - r| over the segment (disturbance rejection)                         [K]
  recovery_time    settling_time of a disturbance segment: time until |y - r| <= band for good  [s]
  detection_latency  t(first sample with the expected fault bit latched) - t_injection          [s]
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


def _segment(t: np.ndarray, y: np.ndarray, t0: float, t1: float | None) -> tuple[np.ndarray, np.ndarray]:
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    if t.ndim != 1 or t.shape != y.shape:
        raise ValueError("t and y must be 1-D arrays of the same length")
    if np.any(np.diff(t) <= 0):
        raise ValueError("t must be strictly increasing")
    mask = (t >= t0) & (t <= (t1 if t1 is not None else t[-1]))
    if mask.sum() < 2:
        raise ValueError("segment needs at least two samples")
    return t[mask], y[mask]


def _crossing(t: np.ndarray, y: np.ndarray, level: float, rising: bool) -> float | None:
    """First interpolated time at which y reaches ``level`` in the given direction."""
    s = (y - level) if rising else (level - y)
    idx = np.flatnonzero(s >= 0)
    if idx.size == 0:
        return None
    i = int(idx[0])
    if i == 0:
        return float(t[0])
    s0, s1 = s[i - 1], s[i]
    return float(t[i - 1] + (t[i] - t[i - 1]) * (-s0) / (s1 - s0))


def overshoot(t, y, r: float, t0: float, t1: float | None = None) -> tuple[float, float]:
    _, ys = _segment(t, y, t0, t1)
    d = r - ys[0]
    if d == 0:
        return 0.0, 0.0
    ov = max(0.0, float(np.max(np.sign(d) * (ys - r))))
    return ov, float(100.0 * ov / abs(d))


def rise_time(t, y, r: float, t0: float, t1: float | None = None, lo: float = 0.1, hi: float = 0.9) -> float | None:
    ts, ys = _segment(t, y, t0, t1)
    y0 = ys[0]
    d = r - y0
    if d == 0:
        return None
    rising = d > 0
    t_lo = _crossing(ts, ys, y0 + lo * d, rising)
    t_hi = _crossing(ts, ys, y0 + hi * d, rising)
    if t_lo is None or t_hi is None:
        return None
    return t_hi - t_lo


def settling_time(t, y, r: float, t0: float, t1: float | None = None, band: float = 0.5) -> float | None:
    ts, ys = _segment(t, y, t0, t1)
    err = np.abs(ys - r)
    if err[-1] > band:
        return None
    outside = np.flatnonzero(err > band)
    if outside.size == 0:
        return 0.0
    i = int(outside[-1])                       # last sample outside; it enters the band between i and i+1
    e0, e1 = err[i] - band, err[i + 1] - band  # e0 > 0 >= e1
    t_in = ts[i] + (ts[i + 1] - ts[i]) * e0 / (e0 - e1)
    return float(t_in - t0)


def steady_error(t, y, r: float, t0: float, t1: float | None = None, window: float = 30.0) -> float:
    ts, ys = _segment(t, y, t0, t1)
    m = ts >= ts[-1] - window
    return float(np.mean(r - ys[m]))


def _trapz(t: np.ndarray, v: np.ndarray) -> float:
    return float(np.sum(0.5 * (v[1:] + v[:-1]) * np.diff(t)))


def rmse(t, y, r, t0: float, t1: float | None = None) -> float:
    """r may be a scalar or an array aligned with t (time-varying reference)."""
    r_arr = np.broadcast_to(np.asarray(r, dtype=float), np.shape(t))
    ts, e = _segment(t, np.asarray(r_arr) - np.asarray(y, dtype=float), t0, t1)
    return float(np.sqrt(_trapz(ts, e * e) / (ts[-1] - ts[0])))


def iae(t, y, r, t0: float, t1: float | None = None) -> float:
    r_arr = np.broadcast_to(np.asarray(r, dtype=float), np.shape(t))
    ts, e = _segment(t, np.asarray(r_arr) - np.asarray(y, dtype=float), t0, t1)
    return _trapz(ts, np.abs(e))


def integral(t, u, t0: float, t1: float | None = None) -> float:
    ts, us = _segment(t, u, t0, t1)
    return _trapz(ts, us)


def total_variation(t, u, t0: float, t1: float | None = None) -> float:
    _, us = _segment(t, u, t0, t1)
    return float(np.sum(np.abs(np.diff(us))))


def peak_deviation(t, y, r: float, t0: float, t1: float | None = None) -> float:
    _, ys = _segment(t, y, t0, t1)
    return float(np.max(np.abs(ys - r)))


def detection_latency(t, faults_latched, bit: int, t_injection: float) -> float | None:
    t = np.asarray(t, dtype=float)
    f = np.asarray(faults_latched, dtype=np.int64)
    idx = np.flatnonzero(((f & bit) != 0) & (t >= t_injection))
    return float(t[idx[0]] - t_injection) if idx.size else None


@dataclass(frozen=True)
class StepMetrics:
    overshoot_k: float
    overshoot_pct: float
    rise_time_s: float | None
    settling_time_s: float | None
    steady_error_k: float
    rmse_k: float
    iae_ks: float
    effort_s: float
    total_variation: float

    def as_dict(self) -> dict:
        return asdict(self)


def step_metrics(t, y, u, r: float, t0: float, t1: float, band: float = 0.5, window: float = 30.0) -> StepMetrics:
    ov, ov_pct = overshoot(t, y, r, t0, t1)
    return StepMetrics(ov, ov_pct, rise_time(t, y, r, t0, t1), settling_time(t, y, r, t0, t1, band),
                       steady_error(t, y, r, t0, t1, window), rmse(t, y, r, t0, t1), iae(t, y, r, t0, t1),
                       integral(t, u, t0, t1), total_variation(t, u, t0, t1))
