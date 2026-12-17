"""A*, line of sight, inflation and replanning around new obstacles."""
import math
from pathlib import Path

import numpy as np

from inspection_navigation.grid import Grid, distance_field
from inspection_navigation.planner import Planner, astar, densify, line_free, path_length, shortcut

MAP = Path(__file__).resolve().parents[2] / 'inspection_sim' / 'maps' / 'warehouse.yaml'


def dijkstra_cost(cost, start, goal):
    import heapq
    best = {start: 0.0}
    heap = [(0.0, start)]
    while heap:
        c, (i, j) = heapq.heappop(heap)
        if (i, j) == goal:
            return c
        if c > best.get((i, j), math.inf):
            continue
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if not (di or dj):
                    continue
                ni, nj = i + di, j + dj
                if not (0 <= ni < cost.shape[1] and 0 <= nj < cost.shape[0]) or not np.isfinite(cost[nj, ni]):
                    continue
                if di and dj and not (np.isfinite(cost[j, ni]) and np.isfinite(cost[nj, i])):
                    continue
                nc = c + math.hypot(di, dj) * cost[nj, ni]
                if nc < best.get((ni, nj), math.inf):
                    best[(ni, nj)] = nc
                    heapq.heappush(heap, (nc, (ni, nj)))
    return None


def path_cost(cost, cells):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) * cost[b[1], b[0]] for a, b in zip(cells[:-1], cells[1:]))


def test_astar_is_optimal_against_dijkstra():
    rng = np.random.default_rng(3)
    for _ in range(5):
        cost = 1.0 + rng.random((30, 30)) * 3
        cost[rng.random((30, 30)) < 0.2] = np.inf
        cost[0, 0] = cost[29, 29] = 1.0
        cells = astar(cost, (0, 0), (29, 29))
        ref = dijkstra_cost(cost, (0, 0), (29, 29))
        if ref is None:
            assert cells is None
        else:
            assert math.isclose(path_cost(cost, cells), ref, rel_tol=1e-9)


def test_unreachable_goal_returns_none():
    cost = np.ones((10, 10))
    cost[:, 5] = np.inf
    assert astar(cost, (1, 1), (8, 8)) is None


def test_shortcut_keeps_line_of_sight():
    blocked = np.zeros((20, 20), bool)
    blocked[5:15, 10] = True
    cost = np.where(blocked, np.inf, 1.0)
    cells = astar(cost, (2, 10), (18, 10))
    short = shortcut(cells, blocked)
    assert len(short) < len(cells)
    assert all(line_free(blocked, a, b) for a, b in zip(short[:-1], short[1:]))


def test_planner_keeps_clear_of_shelves_and_replans_around_new_obstacle():
    g = Grid.from_map_yaml(MAP)
    pl = Planner(g)
    start, goal = (5.5, 1.0), (5.5, 6.0)
    path = pl.plan(start, goal)
    assert path is not None
    clear = pl.clearance()
    for x, y in densify(path, 0.05):
        i, j = g.world_to_cell(x, y)
        assert clear[j, i] >= pl.inflation - 1e-9
    direct = path_length(path)
    assert direct < 6.0                                      # straight up aisle 1
    # pallet seen across aisle 1 (y 3.15..4.05): the new path goes round through another aisle
    xs, ys = np.meshgrid(np.arange(4.3, 6.7, 0.05), np.arange(3.15, 4.05, 0.05))
    i, j = g.world_to_cell(xs.ravel(), ys.ravel())
    assert pl.add_obstacles(i, j) > 0
    detour = pl.plan(start, goal)
    assert detour is not None and path_length(detour) > direct + 5.0
    assert not any(4.3 <= x <= 6.7 and 3.0 <= y <= 4.2 for x, y in densify(detour, 0.05))


def test_incremental_clearance_matches_full_recomputation():
    """Stamping new obstacle cells must give the same distance field as recomputing it from scratch."""
    occ = np.zeros((60, 80), dtype=bool)
    occ[0, :] = occ[-1, :] = occ[:, 0] = occ[:, -1] = True
    p = Planner(Grid(occ, 0.05, 0.0, 0.0))
    rng = np.random.default_rng(3)
    for _ in range(4):
        p.add_obstacles(rng.integers(1, 79, 15), rng.integers(1, 59, 15))
    full = np.minimum(distance_field(occ, 0.05, p.soft), distance_field(p.dynamic, 0.05, p.soft))
    assert np.allclose(p.clearance(), full)
    p.reset_dynamic()
    assert np.allclose(p.clearance(), distance_field(occ, 0.05, p.soft))



def test_escape_from_inflation_keeps_clear_of_mapped_obstacles():
    """Finding F-7. A robot pushed inside the inflation band by an obstacle mark next to it, just south of the south
    end of shelf_c (x 9.7..10.3, y >= 2.0), must plan out without cutting the shelf corner. With the first
    campaign's unrestricted escape window this exact case gave a path 0.158 m from the shelf (the robot is 0.20 m
    wide from centre to side): the S3 contacts. Tolerance: one grid cell (line-of-sight discretisation)."""
    g = Grid.from_map_yaml(MAP)
    pl = Planner(g)
    start, goal = (9.75, 1.75), (8.5, 5.0)
    i, j = g.world_to_cell(np.array([9.87]), np.array([1.75]))
    pl.add_obstacles(i, j)
    clear, static = pl.clearance(), distance_field(g.occ, g.res, pl.soft)
    si, sj = g.world_to_cell(*start)
    c0 = clear[sj, si]
    assert c0 < pl.inflation and static[sj, si] >= pl.robot_radius   # inside the band only because of the mark
    path = pl.plan(start, goal)
    assert path is not None
    for x, y in densify(path, 0.02):
        ci, cj = g.world_to_cell(x, y)
        assert clear[cj, ci] >= c0 - g.res, (x, y)
        assert static[cj, ci] >= pl.robot_radius - g.res, (x, y, static[cj, ci])


def _box_distance(x: float, y: float) -> float:
    """Distance from (x, y) to the nearest wall or mapped box, from the world description (not the raster)."""
    import yaml
    world = yaml.safe_load((MAP.parents[1] / 'worlds_src' / 'warehouse.yaml').read_text())
    sx, sy = world['size']
    d = min(x, sx - x, y, sy - y)
    for b in world['known']:
        (cx, cy), (bx, by) = b['center'], b['size']
        d = min(d, math.hypot(max(abs(x - cx) - bx / 2, 0.0), max(abs(y - cy) - by / 2, 0.0)))
    return d


def test_shortcut_keeps_the_robot_clear_of_shelf_corners():
    """Finding F-11. From waypoint 6 to waypoint 4 the plain line-of-sight shortcut passed 0.283 m from a shelf
    corner (robot centre), less than the 0.29 m from the centre to a corner of the 0.42 x 0.40 m footprint.
    The clearance-preserving shortcut may not get closer to any obstacle than the A* path it replaces."""
    g = Grid.from_map_yaml(MAP)
    pl = Planner(g)
    path = pl.plan((12.4, 6.5), (8.5, 5.0))
    pts = densify(path, 0.02)[15:-15]
    assert min(_box_distance(x, y) for x, y in pts) >= 0.30
    # the old rule on the same A* cells: the case is real
    cost = pl.cost()
    cells = astar(cost, tuple(int(v) for v in g.world_to_cell(12.4, 6.5)),
                  tuple(int(v) for v in g.world_to_cell(8.5, 5.0)))
    old = shortcut(cells, ~np.isfinite(cost))
    xs, ys = g.cell_to_world([c[0] for c in old], [c[1] for c in old])
    old_pts = densify(list(zip(xs.tolist(), ys.tolist())), 0.02)[15:-15]
    assert min(_box_distance(x, y) for x, y in old_pts) < 0.29


def test_clearance_preserving_shortcut_never_gets_closer_than_astar():
    g = Grid.from_map_yaml(MAP)
    pl = Planner(g)
    cost, clear = pl.cost(), pl.clearance()
    wps = [(5.5, 1.0), (5.5, 5.0), (8.5, 8.9), (8.5, 5.0), (12.6, 1.6), (12.4, 6.5), (2.5, 9.0)]
    for a, b in zip(wps[:-1], wps[1:]):
        cells = astar(cost, tuple(int(v) for v in g.world_to_cell(*a)), tuple(int(v) for v in g.world_to_cell(*b)))
        short = shortcut(cells, ~np.isfinite(cost), clear)
        assert short[0] == cells[0] and short[-1] == cells[-1] and len(short) <= len(cells)
        for p, q in zip(short[:-1], short[1:]):
            k0, k1 = cells.index(p), cells.index(q)
            if k1 == k0 + 1:
                continue                     # consecutive A* cells are kept as they are
            need = min(clear[j, i] for i, j in cells[k0:k1 + 1])
            assert line_free(~np.isfinite(cost), p, q, clear, need - 1e-9)
