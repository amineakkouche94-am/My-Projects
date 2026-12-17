"""Step-response metrics on sampled (t, y) data. Definitions (used in docs and the report):

overshoot(t, y, y0, r)        max(0, max over the segment of s*(y - r)) with s = sign(r - y0), in K
rise_time(t, y, y0, r)        t(first y crossing y0 + 0.9 (r - y0)) - t(first crossing y0 + 0.1 (r - y0)), in s
settling_time(t, y, r, band)  time after t0 from which |y - r| <= band holds until the end of the segment;
                              0 if it holds from the start; None if it never holds at the last sample
peak_deviation(y, r)          max |y - r| over the segment
Inputs are lists of equal length; t in seconds, increasing; t[0] is the start of the segment.
P3 (embedded-sil-validation) extends these definitions with RMSE, control effort and latency.
"""
from __future__ import annotations


def _sign(x: float) -> float:
    return 1.0 if x >= 0 else -1.0


def overshoot(y: list[float], y0: float, r: float) -> float:
    s = _sign(r - y0)
    return max(0.0, max(s * (v - r) for v in y))


def rise_time(t: list[float], y: list[float], y0: float, r: float) -> float | None:
    s = _sign(r - y0)
    lo, hi = y0 + 0.1 * (r - y0), y0 + 0.9 * (r - y0)
    t10 = next((ti for ti, v in zip(t, y) if s * (v - lo) >= 0), None)
    t90 = next((ti for ti, v in zip(t, y) if s * (v - hi) >= 0), None)
    return None if t10 is None or t90 is None else t90 - t10


def settling_time(t: list[float], y: list[float], r: float, band: float) -> float | None:
    if abs(y[-1] - r) > band:
        return None
    last_out = None
    for ti, v in zip(t, y):
        if abs(v - r) > band:
            last_out = ti
    if last_out is None:
        return 0.0
    # first sample inside the band after the last sample outside it
    idx = t.index(last_out) + 1
    return t[idx] - t[0]


def peak_deviation(y: list[float], r: float) -> float:
    return max(abs(v - r) for v in y)
