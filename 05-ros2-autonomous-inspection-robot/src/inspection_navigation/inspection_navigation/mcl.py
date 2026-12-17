"""Monte Carlo localisation on a known map: odometry motion model and LiDAR likelihood field.

Standard formulation (Thrun, Burgard and Fox, Probabilistic Robotics, ch. 5.4 and 6.4): particles are moved by
the odometry increment decomposed into rot1 / trans / rot2 with noise proportional to the motion, weighted by the
likelihood of the scan end points given their distance to the nearest map obstacle, and resampled with the
low-variance sampler when the effective sample size drops below half the particle count.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .grid import Grid, distance_field


@dataclass
class MclParams:
    particles: int = 400
    beams: int = 40                 # scan rays used per update (evenly spread)
    sigma_hit: float = 0.12         # m, std dev of the end-point distance to the nearest obstacle
    z_hit: float = 0.85
    z_rand: float = 0.15
    max_range: float = 8.0
    likelihood_cap: float = 1.0     # m, distance field cap
    alpha: tuple = (0.08, 0.02, 0.08, 0.02)  # rot<-rot, rot<-trans, trans<-trans, trans<-rot
    temperature: float = 3.0        # divides the summed log-likelihood (beams are not independent)
    min_trans: float = 0.03         # m: update only after this much motion ...
    min_rot: float = 0.03           # rad: ... or rotation


def odom_increment(prev, cur):
    """(rot1, trans, rot2) between two poses (x, y, yaw)."""
    dx, dy = cur[0] - prev[0], cur[1] - prev[1]
    trans = math.hypot(dx, dy)
    rot1 = math.atan2(dy, dx) - prev[2] if trans > 1e-4 else 0.0
    rot2 = cur[2] - prev[2] - rot1
    w = lambda a: (a + math.pi) % (2 * math.pi) - math.pi  # noqa: E731
    return w(rot1), trans, w(rot2)


class MonteCarloLocalizer:
    def __init__(self, grid: Grid, params: MclParams | None = None, seed: int = 0):
        self.grid = grid
        self.p = params or MclParams()
        self.rng = np.random.default_rng(seed)
        self.dist = distance_field(grid.occ, grid.res, self.p.likelihood_cap)
        self.x = np.zeros((self.p.particles, 3))
        self.w = np.full(self.p.particles, 1.0 / self.p.particles)
        self.updates = 0
        self.resamples = 0

    def init(self, x: float, y: float, yaw: float, std_xy: float = 0.1, std_yaw: float = 0.05) -> None:
        n = self.p.particles
        self.x[:, 0] = x + self.rng.normal(0, std_xy, n)
        self.x[:, 1] = y + self.rng.normal(0, std_xy, n)
        self.x[:, 2] = yaw + self.rng.normal(0, std_yaw, n)
        self.w[:] = 1.0 / n

    def predict(self, rot1: float, trans: float, rot2: float) -> None:
        a1, a2, a3, a4 = self.p.alpha
        n = self.p.particles
        s_r1 = math.sqrt(a1 * rot1 ** 2 + a2 * trans ** 2)
        s_t = math.sqrt(a3 * trans ** 2 + a4 * (rot1 ** 2 + rot2 ** 2))
        s_r2 = math.sqrt(a1 * rot2 ** 2 + a2 * trans ** 2)
        r1 = rot1 + self.rng.normal(0, s_r1 + 1e-9, n)
        t = trans + self.rng.normal(0, s_t + 1e-9, n)
        r2 = rot2 + self.rng.normal(0, s_r2 + 1e-9, n)
        self.x[:, 0] += t * np.cos(self.x[:, 2] + r1)
        self.x[:, 1] += t * np.sin(self.x[:, 2] + r1)
        self.x[:, 2] += r1 + r2

    def update(self, ranges: np.ndarray, angles: np.ndarray, sensor_xy=(0.0, 0.0)) -> None:
        """Weight the particles with one scan; ranges/angles in the sensor frame, sensor at sensor_xy in base."""
        p = self.p
        ranges = np.asarray(ranges, dtype=float)
        angles = np.asarray(angles, dtype=float)
        valid = np.isfinite(ranges) & (ranges < p.max_range - 0.05) & (ranges > 0.0)
        idx = np.flatnonzero(valid)
        if idx.size < 5:
            return
        idx = idx[np.linspace(0, idx.size - 1, min(p.beams, idx.size)).astype(int)]
        r, a = ranges[idx], angles[idx]
        c, s = np.cos(self.x[:, 2]), np.sin(self.x[:, 2])
        sx = self.x[:, 0] + c * sensor_xy[0] - s * sensor_xy[1]
        sy = self.x[:, 1] + s * sensor_xy[0] + c * sensor_xy[1]
        ex = sx[:, None] + r[None, :] * np.cos(self.x[:, 2:3] + a[None, :])
        ey = sy[:, None] + r[None, :] * np.sin(self.x[:, 2:3] + a[None, :])
        i, j = self.grid.world_to_cell(ex, ey)
        inside = self.grid.in_bounds(i, j)
        d = np.full(ex.shape, p.likelihood_cap)
        d[inside] = self.dist[j[inside], i[inside]]
        lik = p.z_hit * np.exp(-0.5 * (d / p.sigma_hit) ** 2) + p.z_rand / p.max_range
        logw = np.log(lik).sum(axis=1) / p.temperature
        logw += np.log(self.w + 1e-300)
        logw -= logw.max()
        w = np.exp(logw)
        self.w = w / w.sum()
        self.updates += 1
        if 1.0 / np.sum(self.w ** 2) < p.particles / 2:
            self.resample()

    def resample(self) -> None:
        n = self.p.particles
        positions = (self.rng.random() + np.arange(n)) / n
        cum = np.cumsum(self.w)
        cum[-1] = 1.0
        self.x = self.x[np.searchsorted(cum, positions)]
        self.w[:] = 1.0 / n
        self.resamples += 1

    def estimate(self):
        """Weighted mean pose (circular mean for yaw) and the xy standard deviation."""
        w = self.w
        x = float(np.sum(w * self.x[:, 0]))
        y = float(np.sum(w * self.x[:, 1]))
        yaw = float(math.atan2(np.sum(w * np.sin(self.x[:, 2])), np.sum(w * np.cos(self.x[:, 2]))))
        std = float(math.sqrt(np.sum(w * ((self.x[:, 0] - x) ** 2 + (self.x[:, 1] - y) ** 2))))
        return x, y, yaw, std
