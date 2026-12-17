"""Monte Carlo localisation on the warehouse map with simulated scans and biased odometry."""
import math
from pathlib import Path

import numpy as np

from inspection_navigation.grid import Grid, raycast
from inspection_navigation.mcl import MclParams, MonteCarloLocalizer, odom_increment

MAP = Path(__file__).resolve().parents[2] / 'inspection_sim' / 'maps' / 'warehouse.yaml'


def drive(scale_error=0.0, yaw_bias=0.0, seed=0):
    g = Grid.from_map_yaml(MAP)
    rng = np.random.default_rng(seed)
    mcl = MonteCarloLocalizer(g, MclParams(particles=300), seed=seed)
    true = np.array([1.5, 1.2, 0.0])
    odo = true.copy()
    mcl.init(*true)
    angles = np.linspace(-math.pi, math.pi, 90, endpoint=False)
    dt, last_odo = 0.1, odo.copy()
    err_mcl, err_odo = [], []
    for k in range(400):                                    # 40 s: east along the south cross-aisle, then north
        v, w = (0.35, 0.0) if k < 150 else ((0.0, 0.8) if k < 170 else (0.35, 0.0))
        true[0] += v * math.cos(true[2]) * dt
        true[1] += v * math.sin(true[2]) * dt
        true[2] += w * dt
        vo, wo = v * (1 + scale_error), w + yaw_bias        # biased wheel odometry
        odo[0] += vo * math.cos(odo[2]) * dt
        odo[1] += vo * math.sin(odo[2]) * dt
        odo[2] += wo * dt
        inc = odom_increment(last_odo, odo)
        if abs(inc[1]) > 0.03 or abs(inc[0] + inc[2]) > 0.03:
            mcl.predict(*inc)
            ranges = raycast(g, true[0], true[1], angles + true[2], 8.0) + rng.normal(0, 0.01, angles.size)
            mcl.update(ranges, angles)
            last_odo = odo.copy()
        x, y, _, _ = mcl.estimate()
        err_mcl.append(math.hypot(x - true[0], y - true[1]))
        err_odo.append(math.hypot(odo[0] - true[0], odo[1] - true[1]))
    return np.array(err_mcl), np.array(err_odo)


def test_tracks_with_unbiased_odometry():
    e_mcl, _ = drive()
    assert e_mcl.max() < 0.15


def test_corrects_biased_odometry():
    e_mcl, e_odo = drive(scale_error=0.05, yaw_bias=0.02, seed=4)
    assert e_odo[-1] > 0.5                                  # dead reckoning drifts
    assert e_mcl[-50:].max() < 0.2                          # the map keeps the estimate close


def test_odom_increment_roundtrip():
    r1, t, r2 = odom_increment((0.0, 0.0, 0.0), (1.0, 1.0, math.pi / 2))
    assert math.isclose(t, math.sqrt(2)) and math.isclose(r1, math.pi / 4) and math.isclose(r2, math.pi / 4)
