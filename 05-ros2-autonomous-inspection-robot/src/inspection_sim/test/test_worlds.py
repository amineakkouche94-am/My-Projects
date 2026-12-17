"""Worlds, map and scenarios agree: the Gazebo worlds and the occupancy map are generated from one spec, and the
scenarios ask for what they claim (reachable loop in the map, a blocked aisle, an enclosed bay)."""
import re
from pathlib import Path

import numpy as np
import pytest
import yaml

import gen_worlds
from inspection_navigation.grid import Grid
from inspection_navigation.planner import Planner

SIM = Path(__file__).resolve().parents[1]
SPEC = gen_worlds.load_spec()
GRID = Grid.from_map_yaml(SIM / 'maps' / 'warehouse.yaml')
SCENARIOS = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((SIM / 'scenarios').glob('*.yaml'))}


def sdf_boxes(path):
    """(cx, cy, sx, sy) of every static box model in a generated world."""
    out = []
    for chunk in Path(path).read_text().split('<model name=')[1:]:
        box = re.search(r'<box><size>([^<]+)</size>', chunk)
        if box is None:              # ground plane, overhead camera
            continue
        cx, cy = map(float, re.search(r'<pose>([^<]+)</pose>', chunk).group(1).split()[:2])
        sx, sy = map(float, box.group(1).split()[:2])
        out.append((cx, cy, sx, sy))
    return out


def grid_with(boxes):
    """Rasterise boxes (cx, cy, sx, sy) on the map's grid."""
    occ = np.zeros_like(GRID.occ)
    xs, ys = GRID.cell_to_world(np.arange(GRID.nx), np.arange(GRID.ny))
    X, Y = np.meshgrid(xs, ys)
    for cx, cy, sx, sy in boxes:
        occ |= (np.abs(X - cx) <= sx / 2) & (np.abs(Y - cy) <= sy / 2)
    return Grid(occ, GRID.res, GRID.ox, GRID.oy)


def test_map_matches_open_world():
    """Cells occupied in the map and in the rasterised open-world SDF agree except along box edges."""
    g = grid_with(sdf_boxes(SIM / 'worlds' / 'warehouse_open.sdf'))
    diff = np.count_nonzero(g.occ != GRID.occ)
    assert diff <= 0.02 * np.count_nonzero(GRID.occ)


@pytest.mark.parametrize('variant,extra', [('open', 0), ('blocked_aisle', 1), ('closed_bay', 2)])
def test_world_variants_add_only_unmapped_boxes(variant, extra):
    open_boxes = sdf_boxes(SIM / 'worlds' / 'warehouse_open.sdf')
    boxes = sdf_boxes(SIM / 'worlds' / f'warehouse_{variant}.sdf')
    assert len(boxes) == len(open_boxes) + extra
    assert set(open_boxes) <= set(boxes)


def test_every_navigation_waypoint_is_reachable_in_the_map():
    for name, sc in SCENARIOS.items():
        if sc['controller'] != 'navigation':
            continue
        planner = Planner(GRID)
        pos = sc['start'][:2]
        for wp in sc['waypoints']:
            path = planner.plan(pos, wp)
            assert path is not None, f'{name}: {pos} -> {wp}'
            pos = wp


def test_blocked_aisle_cuts_the_direct_route_but_leaves_a_detour():
    variant = grid_with(sdf_boxes(SIM / 'worlds' / 'warehouse_blocked_aisle.sdf'))
    p_map, p_real = Planner(GRID), Planner(variant)
    a, b = (5.5, 1.0), (5.5, 5.0)
    direct = p_map.plan(a, b)
    detour = p_real.plan(a, b)
    assert direct is not None and detour is not None
    length = lambda pts: sum(np.hypot(np.diff([p[0] for p in pts]), np.diff([p[1] for p in pts])))  # noqa: E731
    assert length(detour) > length(direct) + 5.0


def test_closed_bay_waypoint_is_enclosed():
    variant = grid_with(sdf_boxes(SIM / 'worlds' / 'warehouse_closed_bay.sdf'))
    assert Planner(variant).plan((8.5, 5.0), (12.6, 1.6)) is None
    assert Planner(GRID).plan((8.5, 5.0), (12.6, 1.6)) is not None
