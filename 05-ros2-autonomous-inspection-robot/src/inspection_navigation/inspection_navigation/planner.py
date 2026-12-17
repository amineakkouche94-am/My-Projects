"""Global planner: A* on an inflated occupancy grid with a soft clearance cost, then line-of-sight shortcutting."""
from __future__ import annotations

import heapq
import math

import numpy as np

from .grid import Grid, distance_field

SQRT2 = math.sqrt(2.0)
NEIGHBOURS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
              (1, 1, SQRT2), (1, -1, SQRT2), (-1, 1, SQRT2), (-1, -1, SQRT2)]


def astar(cost: np.ndarray, start: tuple[int, int], goal: tuple[int, int]):
    """8-connected A*; cost[j, i] >= 1 is the price of entering a cell, inf = blocked.

    Returns the list of (i, j) cells from start to goal, or None. The octile heuristic is admissible because every
    step costs at least its length.
    """
    ny, nx = cost.shape
    gi, gj = goal
    if not (0 <= gi < nx and 0 <= gj < ny) or not np.isfinite(cost[gj, gi]):
        return None
    c = cost.tolist()                                      # plain lists: much faster than numpy scalar access
    inf = math.inf

    def h(i, j):
        dx, dy = abs(i - gi), abs(j - gj)
        return (dx + dy) + (SQRT2 - 2.0) * min(dx, dy)

    g = {start: 0.0}
    parent = {start: None}
    heap = [(h(*start), 0.0, start)]
    closed = set()
    while heap:
        _, gc, cell = heapq.heappop(heap)
        if cell in closed:
            continue
        if cell == goal:
            path = []
            while cell is not None:
                path.append(cell)
                cell = parent[cell]
            return path[::-1]
        closed.add(cell)
        ci, cj = cell
        for di, dj, length in NEIGHBOURS:
            ni, nj = ci + di, cj + dj
            if not (0 <= ni < nx and 0 <= nj < ny):
                continue
            cn = c[nj][ni]
            if cn == inf:
                continue
            if di and dj and (c[cj][ni] == inf or c[nj][ci] == inf):
                continue                                   # no corner cutting between blocked cells
            ng = gc + length * cn
            if ng < g.get((ni, nj), inf):
                g[(ni, nj)] = ng
                parent[(ni, nj)] = cell
                heapq.heappush(heap, (ng + h(ni, nj), ng, (ni, nj)))
    return None


def line_free(blocked: np.ndarray, a: tuple[int, int], b: tuple[int, int], clear: np.ndarray | None = None,
              need: float = 0.0) -> bool:
    """True if no cell on the supercover-like Bresenham line from a to b is blocked (and, with `clear`, none has
    a clearance below `need`). Stops at the first offending cell."""
    (i0, j0), (i1, j1) = a, b
    n = max(abs(i1 - i0), abs(j1 - j0)) * 2 + 1
    for t in np.linspace(0.0, 1.0, n):
        i = int(round(i0 + (i1 - i0) * t))
        j = int(round(j0 + (j1 - j0) * t))
        if blocked[j, i] or (clear is not None and clear[j, i] < need):
            return False
    return True


def shortcut(path: list[tuple[int, int]], blocked: np.ndarray,
             clear: np.ndarray | None = None) -> list[tuple[int, int]]:
    """Greedy line-of-sight simplification: keep a cell only where the straight line would cross a blocked cell.

    With `clear` (clearance per cell), a straight line may also replace a stretch of the path only if it stays at
    least as far from every obstacle as that stretch did. Without that rule the shortcut ignores the clearance
    cost and pulls the path tight against the inflation border at every corner (finding F-11)."""
    if len(path) <= 2:
        return list(path)
    out = [path[0]]
    k = 0
    while k < len(path) - 1:
        if clear is not None:
            need = [0.0] * len(path)            # need[f] = smallest clearance on path[k..f]
            m = math.inf
            for f in range(k, len(path)):
                i, j = path[f]
                m = min(m, float(clear[j, i]))
                need[f] = m
        far = len(path) - 1
        while far > k + 1:
            if clear is None:
                if line_free(blocked, path[k], path[far]):
                    break
            elif line_free(blocked, path[k], path[far], clear, need[far] - 1e-9):
                break
            far -= 1
        out.append(path[far])
        k = far
    return out


class Planner:
    """Plans on the static map plus a layer of obstacles seen by the LiDAR during the mission."""

    def __init__(self, grid: Grid, robot_radius: float = 0.27, margin: float = 0.05,
                 soft_clearance: float = 0.7, soft_weight: float = 4.0):
        self.grid = grid
        self.robot_radius = robot_radius
        self.inflation = robot_radius + margin
        self.soft = soft_clearance
        self.weight = soft_weight
        self.dynamic = np.zeros_like(grid.occ)
        self._static_dist = distance_field(grid.occ, grid.res, self.soft)
        self._clear = self._static_dist.copy()
        self._cost = None
        r = int(math.ceil(self.soft / grid.res))
        dj, di = np.mgrid[-r:r + 1, -r:r + 1]
        self._kernel = np.minimum(np.hypot(di, dj) * grid.res, self.soft)   # distance to the window centre
        self._r = r

    def reset_dynamic(self) -> None:
        self.dynamic[:] = False
        self._clear = self._static_dist.copy()
        self._cost = None

    def add_obstacles(self, cells_i: np.ndarray, cells_j: np.ndarray) -> int:
        """Mark cells as occupied; returns how many were new."""
        ok = self.grid.in_bounds(cells_i, cells_j)
        ci, cj = cells_i[ok], cells_j[ok]
        new = int(np.count_nonzero(~self.dynamic[cj, ci] & ~self.grid.occ[cj, ci]))
        if new:
            fresh = ~self.dynamic[cj, ci] & ~self.grid.occ[cj, ci]
            self.dynamic[cj, ci] = True
            self._stamp(ci[fresh], cj[fresh])
            self._cost = None
        return new

    def _stamp(self, cells_i, cells_j) -> None:
        """Lower the clearance around new obstacle cells (incremental update of the distance field)."""
        r, ny, nx = self._r, self.grid.ny, self.grid.nx
        for i, j in zip(np.atleast_1d(cells_i).tolist(), np.atleast_1d(cells_j).tolist()):
            j0, j1, i0, i1 = max(j - r, 0), min(j + r + 1, ny), max(i - r, 0), min(i + r + 1, nx)
            k = self._kernel[j0 - j + r:j1 - j + r, i0 - i + r:i1 - i + r]
            np.minimum(self._clear[j0:j1, i0:i1], k, out=self._clear[j0:j1, i0:i1])

    def clearance(self) -> np.ndarray:
        """Distance (m, capped) to the nearest static or dynamic obstacle."""
        return self._clear

    def cost(self) -> np.ndarray:
        if self._cost is None:
            d = self.clearance()
            c = 1.0 + self.weight * np.clip((self.soft - d) / (self.soft - self.inflation), 0.0, 1.0)
            c[d < self.inflation] = np.inf
            self._cost = c
        return self._cost

    def blocked(self) -> np.ndarray:
        return ~np.isfinite(self.cost())

    def plan(self, start_xy, goal_xy):
        """Waypoints (x, y) from start to goal, or None if the goal cannot be reached."""
        g = self.grid
        si, sj = (int(v) for v in g.world_to_cell(*start_xy))
        gi, gj = (int(v) for v in g.world_to_cell(*goal_xy))
        if not (g.in_bounds(si, sj) and g.in_bounds(gi, gj)):
            return None
        cost = self.cost().copy()
        if not np.isfinite(cost[sj, si]):
            # The robot stands inside the inflation band (after an emergency stop, or because new obstacle marks
            # appeared next to it). Let it plan out through nearby cells, but only through cells that (1) are at
            # least as far from every obstacle as the start cell, and (2) keep the robot radius from every mapped
            # obstacle, unless the start is already closer, in which case that distance may not decrease either.
            # Finding F-7: an unrestricted escape window let a plan cut a shelf corner (first campaign, S3).
            r = int(math.ceil(self.inflation / g.res))
            j0, j1 = max(sj - r, 0), min(sj + r + 1, g.ny)
            i0, i1 = max(si - r, 0), min(si + r + 1, g.nx)
            clear, static = self.clearance(), self._static_dist
            need_all = float(clear[sj, si]) - 1e-9
            need_static = min(float(static[sj, si]), self.robot_radius) - 1e-9
            win = cost[j0:j1, i0:i1]
            ok = (~np.isfinite(win) & (clear[j0:j1, i0:i1] >= need_all)
                  & (static[j0:j1, i0:i1] >= need_static))
            win[ok] = 1.0 + self.weight
        cells = astar(cost, (si, sj), (gi, gj))
        if cells is None:
            return None
        cells = shortcut(cells, ~np.isfinite(cost), self.clearance())
        xs, ys = g.cell_to_world([c[0] for c in cells], [c[1] for c in cells])
        pts = list(zip(xs.tolist(), ys.tolist()))
        pts[0] = (float(start_xy[0]), float(start_xy[1]))
        pts[-1] = (float(goal_xy[0]), float(goal_xy[1]))
        return pts


def densify(points, spacing: float = 0.1):
    """Insert points along each segment so that consecutive points are at most `spacing` apart."""
    out = [points[0]]
    for (x0, y0), (x1, y1) in zip(points[:-1], points[1:]):
        n = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / spacing)))
        out += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(1, n + 1)]
    return out


def path_length(points) -> float:
    return float(sum(math.hypot(x1 - x0, y1 - y0) for (x0, y0), (x1, y1) in zip(points[:-1], points[1:])))
