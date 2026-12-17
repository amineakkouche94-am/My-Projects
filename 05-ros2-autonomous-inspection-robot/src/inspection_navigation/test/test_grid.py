"""Occupancy grid: PGM loading, coordinates, distance field, ray casting."""
import math
from pathlib import Path

import numpy as np

from inspection_navigation.grid import Grid, distance_field, raycast

MAP = Path(__file__).resolve().parents[2] / 'inspection_sim' / 'maps' / 'warehouse.yaml'


def test_map_loads_with_lowest_row_first():
    g = Grid.from_map_yaml(MAP)
    assert (g.nx, g.ny) == (286, 206) and g.res == 0.05
    assert g.occ[0, :].all() and g.occ[-1, :].all()          # boundary walls south and north
    assert g.occupied_at(4.0, 5.0) and not g.occupied_at(5.5, 5.0)   # shelf_a vs aisle 1
    assert g.occupied_at(12.6, 3.3) and not g.occupied_at(13.0, 1.6)  # bay wall vs bay interior


def test_world_cell_roundtrip():
    g = Grid(np.zeros((10, 20), bool), 0.1, -1.0, 2.0)
    i, j = g.world_to_cell(0.05, 2.95)
    assert (int(i), int(j)) == (10, 9)
    x, y = g.cell_to_world(i, j)
    assert math.isclose(float(x), 0.05) and math.isclose(float(y), 2.95)
    assert bool(g.occupied_at(-5.0, 0.0))                    # outside the map counts as occupied


def test_distance_field_matches_brute_force():
    rng = np.random.default_rng(1)
    occ = rng.random((25, 30)) < 0.03
    d = distance_field(occ, 0.05, 0.6)
    pts = np.argwhere(occ)
    for j, i in [(0, 0), (12, 15), (24, 29), (5, 20)]:
        brute = min(0.6, min(math.hypot(i - pi, j - pj) * 0.05 for pj, pi in pts))
        assert math.isclose(d[j, i], brute, abs_tol=1e-9)


def test_raycast_hits_wall_at_expected_range():
    occ = np.zeros((40, 40), bool)
    occ[:, 30] = True                                       # wall at x in [3.0, 3.1)
    g = Grid(occ, 0.1, 0.0, 0.0)
    r = raycast(g, 1.0, 2.0, np.array([0.0, math.pi / 2]), 8.0, step=0.01)
    assert abs(r[0] - 2.0) < 0.02                            # 1.0 -> 3.0
    assert abs(r[1] - 2.0) < 0.02                            # out of the map at y = 4.0 counts as a hit
