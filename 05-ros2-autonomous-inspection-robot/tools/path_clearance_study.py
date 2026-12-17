#!/usr/bin/env python3
"""Finding F-11: true geometric clearance of planned paths with and without the clearance-preserving shortcut.

Plans from 150 random free start points to the 8 mission waypoints on the static warehouse map, once with the plain
line-of-sight shortcut and once with the clearance-preserving one, and measures the distance from each path (sampled
every 0.02 m, first and last 0.3 m excluded) to the nearest wall or mapped box, using the box geometry from
src/inspection_sim/worlds_src/warehouse.yaml rather than the rasterised map. Writes
results/evidence/path_clearance_study.txt.

Usage: python3 tools/path_clearance_study.py
"""
from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src' / 'inspection_navigation'))
from inspection_navigation import planner as P  # noqa: E402
from inspection_navigation.grid import Grid  # noqa: E402

FOOTPRINT_HALF_DIAGONAL = math.hypot(0.21, 0.20)   # 0.42 x 0.40 m footprint (docs/robot.md)


def main() -> int:
    world = yaml.safe_load((ROOT / 'src/inspection_sim/worlds_src/warehouse.yaml').read_text())
    sx_w, sy_w = world['size']
    boxes = world['known']

    def geo(x: float, y: float) -> float:
        d = min(x, sx_w - x, y, sy_w - y)
        for b in boxes:
            (cx, cy), (bx, by) = b['center'], b['size']
            d = min(d, math.hypot(max(abs(x - cx) - bx / 2, 0.0), max(abs(y - cy) - by / 2, 0.0)))
        return d

    scen = yaml.safe_load((ROOT / 'src/inspection_sim/scenarios/S1_open_inspection.yaml').read_text())
    wps = [tuple(w) for w in scen['waypoints']]
    g = Grid.from_map_yaml(ROOT / 'src/inspection_sim/maps/warehouse.yaml')
    pl = P.Planner(g)
    clear = pl.clearance()
    rnd = random.Random(0)
    starts = []
    while len(starts) < 150:
        x, y = rnd.uniform(0.3, sx_w - 0.3), rnd.uniform(0.3, sy_w - 0.3)
        i, j = g.world_to_cell(x, y)
        if clear[j, i] >= pl.inflation:
            starts.append((x, y))
    original = P.shortcut
    lines = [__doc__.strip().split('\n')[0], '',
             f'Footprint half-diagonal (robot centre to footprint corner): {FOOTPRINT_HALF_DIAGONAL:.3f} m; '
             f'planner inflation {pl.inflation:.2f} m on a {g.res:.2f} m grid.', '']
    for name, fn in (('line-of-sight shortcut (before F-11)', lambda c, b, _cl: original(c, b)),
                     ('clearance-preserving shortcut (after F-11)', original)):
        P.shortcut = fn
        worst, length, times = [], 0.0, []
        for s in starts:
            for goal in wps:
                if math.hypot(s[0] - goal[0], s[1] - goal[1]) < 0.5:
                    continue
                t0 = time.perf_counter()
                path = pl.plan(s, goal)
                times.append(time.perf_counter() - t0)
                if path is None:
                    continue
                pts = P.densify(path, 0.02)
                inner = pts[15:-15] if len(pts) > 40 else pts
                worst.append(min(geo(*q) for q in inner))
                length += P.path_length(path)
        w = np.array(worst)
        lines += [f'{name}:',
                  f'  plans {len(w)}, mean length {length / len(w):.2f} m, '
                  f'planning time mean {1e3 * np.mean(times):.0f} ms, max {1e3 * np.max(times):.0f} ms',
                  f'  closest approach of the robot centre to a wall or box: min {w.min():.3f} m, '
                  f'5th percentile {np.percentile(w, 5):.3f} m, median {np.median(w):.3f} m',
                  f'  plans closer than the footprint half-diagonal ({FOOTPRINT_HALF_DIAGONAL:.2f} m): '
                  f'{np.mean(w < FOOTPRINT_HALF_DIAGONAL):.1%}; closer than 0.30 m: {np.mean(w < 0.30):.1%}', '']
    P.shortcut = original
    out = ROOT / 'results' / 'evidence' / 'path_clearance_study.txt'
    out.write_text('\n'.join(lines) + '\n')
    print(out.read_text())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
