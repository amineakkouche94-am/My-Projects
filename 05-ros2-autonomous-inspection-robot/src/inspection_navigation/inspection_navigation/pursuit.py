"""Pure-pursuit path tracking for a differential-drive robot."""
from __future__ import annotations

import math
from dataclasses import dataclass


def wrap(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


@dataclass
class PursuitParams:
    lookahead: float = 0.45        # m
    v_max: float = 0.35            # m/s
    w_max: float = 1.2             # rad/s
    goal_tolerance: float = 0.15   # m
    rotate_threshold: float = 1.0  # rad: turn on the spot above this heading error
    align_threshold: float = 0.3   # rad: once turning on the spot, keep turning until below this (F-9)
    slow_radius: float = 0.6       # m: slow down linearly inside this distance to the goal
    k_rotate: float = 1.5          # rad/s per rad when turning on the spot


class PurePursuit:
    def __init__(self, params: PursuitParams | None = None):
        self.p = params or PursuitParams()
        self.path: list[tuple[float, float]] = []
        self.idx = 0
        self.rotating = False

    def set_path(self, path) -> None:
        self.path = list(path)
        self.idx = 0
        # a new path starts with an alignment check: the robot turns on the spot first if it does not
        # already face the path within align_threshold (F-9)
        self.rotating = True

    def remaining(self, x: float, y: float) -> float:
        if not self.path:
            return 0.0
        pts = [(x, y)] + self.path[self.idx + 1:]
        return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts[:-1], pts[1:]))

    def step(self, x: float, y: float, yaw: float):
        """Return (v, w, done) for the current pose."""
        p = self.p
        if not self.path:
            return 0.0, 0.0, True
        gx, gy = self.path[-1]
        d_goal = math.hypot(gx - x, gy - y)
        if d_goal < p.goal_tolerance:
            return 0.0, 0.0, True
        # progress: closest path point at or after the current index (a small window keeps it monotonic)
        best, best_d = self.idx, math.inf
        for k in range(self.idx, min(len(self.path), self.idx + 40)):
            d = math.hypot(self.path[k][0] - x, self.path[k][1] - y)
            if d < best_d:
                best, best_d = k, d
        self.idx = best
        target = self.path[-1]
        for k in range(self.idx, len(self.path)):
            if math.hypot(self.path[k][0] - x, self.path[k][1] - y) >= p.lookahead:
                target = self.path[k]
                break
        alpha = wrap(math.atan2(target[1] - y, target[0] - x) - yaw)
        # Hysteresis (F-9): start turning on the spot above rotate_threshold, stop only below align_threshold.
        # Without it the robot left the turn with up to 1 rad of heading error and drove an arc of about
        # 0.3 m radius, which took it 0.14 m off its path towards a shelf corner in S3.
        if abs(alpha) > p.rotate_threshold:
            self.rotating = True
        elif abs(alpha) < p.align_threshold:
            self.rotating = False
        if self.rotating:
            w = max(-p.w_max, min(p.w_max, p.k_rotate * alpha))
            return 0.0, w, False
        ld = max(math.hypot(target[0] - x, target[1] - y), 1e-3)
        curvature = 2.0 * math.sin(alpha) / ld
        v = p.v_max * min(1.0, d_goal / p.slow_radius) / (1.0 + 0.6 * abs(curvature))
        v = max(v, 0.05)
        w = curvature * v
        if abs(w) > p.w_max:
            v *= p.w_max / abs(w)
            w = math.copysign(p.w_max, w)
        return v, w, False
