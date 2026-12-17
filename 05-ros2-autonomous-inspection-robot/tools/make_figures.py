#!/usr/bin/env python3
"""Figures from the recorded runs: trajectories on the map, localisation error over time, teleop baseline.

Usage: python3 tools/make_figures.py   (reads results/runs, writes docs/figures/*.png)
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src' / 'inspection_navigation'))
import plot_style as ps  # noqa: E402
from matplotlib import pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from inspection_navigation.grid import Grid  # noqa: E402

SIM = ROOT / 'src' / 'inspection_sim'
FIG = ROOT / 'docs' / 'figures'
RUNS = ROOT / 'results' / 'runs'
SPEC = yaml.safe_load((SIM / 'worlds_src' / 'warehouse.yaml').read_text())
GRID = Grid.from_map_yaml(SIM / 'maps' / 'warehouse.yaml')
UNMAPPED = '#C8662A'


def ts(run: Path) -> dict[str, np.ndarray]:
    with open(run / 'timeseries.csv') as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}


def draw_map(ax, variant: str) -> None:
    extent = [GRID.ox, GRID.ox + GRID.nx * GRID.res, GRID.oy, GRID.oy + GRID.ny * GRID.res]
    ax.imshow(np.where(GRID.occ, 0.55, 1.0), cmap='gray', vmin=0, vmax=1, origin='lower', extent=extent,
              interpolation='nearest')
    for b in SPEC['variants'][variant]:
        (cx, cy), (sx, sy) = b['center'], b['size']
        ax.add_patch(Rectangle((cx - sx / 2, cy - sy / 2), sx, sy, facecolor=UNMAPPED, alpha=0.35,
                               edgecolor=UNMAPPED, lw=1.0, hatch='///'))
    ax.set_xlim(-0.3, 14.3)
    ax.set_ylim(-0.3, 10.3)
    ax.set_aspect('equal')
    ax.grid(False)
    ax.tick_params(labelsize=7)


TITLES = {'S1_open_inspection': 'S1 open warehouse', 'S2_blocked_aisle': 'S2 blocked aisle',
          'S3_closed_bay': 'S3 closed bay', 'S4_odom_fault_mcl': 'S4 odometry fault, MCL',
          'S5_odom_fault_dead_reckoning': 'S5 odometry fault, dead reckoning',
          'S6_teleop_baseline': 'S6 scripted teleop (open loop)'}


def trajectories() -> None:
    names = sorted(p.name for p in RUNS.iterdir() if p.is_dir())
    fig, axes = plt.subplots(2, 3, figsize=(11.5, 7.0))
    for ax, name in zip(axes.flat, names):
        sc = yaml.safe_load((SIM / 'scenarios' / f'{name}.yaml').read_text())
        run = RUNS / name / 'seed_1'
        draw_map(ax, sc['world'])
        if not (run / 'timeseries.csv').exists():
            ax.set_title(f'{name}: no run')
            continue
        d = ts(run)
        ax.plot(d['gt_x'], d['gt_y'], color=ps.SERIES[0], lw=1.4, label='ground truth')
        if sc['controller'] == 'navigation' and sc['localizer']['mode'] == 'odom':
            ax.plot(d['est_x'], d['est_y'], color=ps.SERIES[1], lw=1.2, ls='--', label='robot belief')
        obs = run / 'obstacles_seen.csv'
        if obs.exists():
            o = np.loadtxt(obs, delimiter=',', skiprows=1, ndmin=2)
            if o.size:
                ax.scatter(o[:, 0], o[:, 1], s=2, color=ps.INK, label='LiDAR obstacle layer', zorder=3)
        for k, (wx, wy) in enumerate(sc.get('waypoints', []), start=1):
            ax.plot(wx, wy, marker='o', ms=9, mfc='white', mec=ps.SERIES[2], mew=1.6, zorder=4)
            ax.text(wx, wy, str(k), ha='center', va='center', fontsize=6.5, color=ps.INK, zorder=5)
        sx, sy, _ = sc['start']
        ax.plot(sx, sy, marker='s', ms=6, color=ps.INK, zorder=4)
        res = json.loads((run / 'mission_result.json').read_text())
        met = json.loads((run / 'metrics.json').read_text()) if (run / 'metrics.json').exists() else {}
        if 'reached' in res:
            sub = f"reported {res['reached']}/{res['waypoints']}"
            if 'waypoints_visited_gt' in met:
                sub += f", true {met['waypoints_visited_gt']}/{res['waypoints']}"
            sub += f", replans {res['replans']}"
        else:
            sub = f"end error {res.get('end_position_error_m', float('nan')):.2f} m"
        ax.set_title(f'{TITLES.get(name, name)}\n{sub}', fontsize=8.5)
    handles = [plt.Line2D([], [], color=ps.SERIES[0], lw=1.4, label='ground-truth path'),
               plt.Line2D([], [], color=ps.SERIES[1], lw=1.2, ls='--', label='robot belief (S5 only)'),
               plt.Line2D([], [], marker='o', ls='', ms=7, mfc='white', mec=ps.SERIES[2], label='waypoint'),
               plt.Line2D([], [], marker='.', ls='', color=ps.INK, label='obstacle cells marked from LiDAR'),
               Rectangle((0, 0), 1, 1, facecolor=UNMAPPED, alpha=0.35, hatch='///', label='unmapped obstacle')]
    fig.legend(handles=handles, loc='lower center', ncol=5, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=2.2)
    ps.save(fig, FIG / 'trajectories.png')


def localisation_error() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    for c, (name, label) in enumerate([('S1_open_inspection', 'S1 MCL, no fault'),
                                       ('S4_odom_fault_mcl', 'S4 MCL, odometry fault'),
                                       ('S5_odom_fault_dead_reckoning', 'S5 dead reckoning, odometry fault')]):
        run = RUNS / name / 'seed_1'
        if not (run / 'timeseries.csv').exists():
            continue
        d = ts(run)
        ok = ~np.isnan(d['est_x'])
        t = d['t'][ok] - d['t'][ok][0]
        e = np.hypot(d['est_x'][ok] - d['gt_x'][ok], d['est_y'][ok] - d['gt_y'][ok])
        ax.plot(t, e, color=ps.SERIES[c], lw=1.4, label=label)
    ax.set_xlabel('time since start (s, simulation)')
    ax.set_ylabel('position error (m, log scale)')
    ax.set_title('Localisation error against Gazebo ground truth (seed 1)')
    ax.set_yscale('log')                     # one axis; log so that 0.03 m and 9 m are both readable
    ax.set_ylim(0.003, 20)
    ax.set_yticks([0.01, 0.1, 1, 10], labels=['0.01', '0.1', '1', '10'])
    ax.legend(loc='upper left', fontsize=7.5, ncol=3, frameon=False)
    ps.save(fig, FIG / 'localisation_error.png')


def teleop() -> None:
    sc = yaml.safe_load((SIM / 'scenarios' / 'S6_teleop_baseline.yaml').read_text())
    fig, ax = plt.subplots(figsize=(4.6, 5.0))
    x0, y0, _ = sc['start']
    side = sc['teleop']['side']
    sq = np.array([[x0, y0], [x0 + side, y0], [x0 + side, y0 + side], [x0, y0 + side], [x0, y0]])
    ax.plot(sq[:, 0], sq[:, 1], color=ps.NEUTRAL, lw=1.2, ls='--', label='commanded square (nominal)')
    runs = sorted((RUNS / 'S6_teleop_baseline').glob('seed_*'))
    paths = [ts(run) for run in runs]
    ends = [json.loads((run / 'mission_result.json').read_text())['end_ground_truth'][:2] for run in runs]
    spread = max(math.hypot(a[0] - b[0], a[1] - b[1]) for a in ends for b in ends)
    for c, d in enumerate(paths):
        label = (f'ground truth, seeds 1–{len(paths)} (end points within {100 * spread:.1f} cm of each other)'
                 if c == 0 else None)
        ax.plot(d['gt_x'], d['gt_y'], color=ps.SERIES[0], lw=1.2, alpha=0.9, label=label)
    ax.plot(*paths[0]['gt_x'][[0]], *paths[0]['gt_y'][[0]], marker='s', ms=6, color=ps.INK, ls='', label='start')
    ax.plot(paths[0]['gt_x'][-1], paths[0]['gt_y'][-1], marker='x', ms=7, mew=1.6, color=ps.INK, ls='',
            label='end (seed 1)')
    ax.set_aspect('equal')
    ax.set_xlabel('x (m)')
    ax.set_ylabel('y (m)')
    ax.set_title('Open-loop teleop baseline: two laps')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.16), fontsize=7, frameon=False, ncol=1)
    ps.save(fig, FIG / 'teleop_baseline.png')


def main() -> int:
    ps.apply()
    FIG.mkdir(parents=True, exist_ok=True)
    trajectories()
    localisation_error()
    teleop()
    print('figures written to', FIG.relative_to(FIG.parents[1]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
