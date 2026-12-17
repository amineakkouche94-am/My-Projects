#!/usr/bin/env python3
"""Turn the recorded runs (results/runs/<scenario>/seed_<n>/) into metrics, a summary and figures.

Per run: mission outcome (from the action result), ground-truth route length, completion time, collisions and
minimum clearance (robot footprint against the world's boxes, from Gazebo ground truth), localisation error
(estimate vs ground truth), path-tracking error (ground truth vs active plan) and, for every waypoint, the closest
ground-truth approach (did the robot really get there, whatever it believed).
Diagnostic (not an acceptance bound, added after the first campaign runs): the cells the navigator marked in its
LiDAR obstacle layer (obstacles_seen.csv), split into marks on an unmapped box of the scenario and phantom marks
elsewhere.

Usage: python3 tools/analyse_runs.py [results_dir]
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCEN_DIR = ROOT / 'src' / 'inspection_sim' / 'scenarios'
CONTACT_M = 0.01           # footprint closer than this to a box counts as contact
REACH_M = 0.30             # ground-truth closest approach within this = waypoint really visited
MOVING_V = 0.05
MARK_TOL_M = 0.30         # a marked cell centre within this of an unmapped box counts as a true mark
DEPARTURE_M = 1.0         # m of true path before waypoint approaches are counted (F-13)


def load_ts(path: Path) -> list[dict]:
    with open(path) as f:
        return [{k: (float(v) if k != 'plan_id' else int(v)) for k, v in row.items()} for row in csv.DictReader(f)]


def contacts(ts: list[dict]) -> tuple[int, float]:
    """Number of separate contact events and total time in contact (s)."""
    events, in_contact, t_contact = 0, False, 0.0
    for a, b in zip(ts[:-1], ts[1:]):
        c = b['clearance_m'] < CONTACT_M
        if c and not in_contact:
            events += 1
        if c:
            t_contact += b['t'] - a['t']
        in_contact = c
    return events, t_contact


def rect_dist(x: float, y: float, box: dict) -> float:
    cx, cy = box['center']
    hx, hy = box['size'][0] / 2, box['size'][1] / 2
    return math.hypot(max(abs(x - cx) - hx, 0.0), max(abs(y - cy) - hy, 0.0))


def obstacle_marks(run: Path, sc: dict) -> dict | None:
    f = run / 'obstacles_seen.csv'
    if not f.exists():
        return None
    with open(f) as fh:
        cells = [(float(r['x']), float(r['y'])) for r in csv.DictReader(fh)]
    spec = yaml.safe_load((ROOT / 'src' / 'inspection_sim' / 'worlds_src' / 'warehouse.yaml').read_text())
    unmapped = spec['variants'].get(sc['world'], [])
    true = [c for c in cells if any(rect_dist(*c, b) <= MARK_TOL_M for b in unmapped)]
    detected = [b['name'] for b in unmapped if any(rect_dist(*c, b) <= MARK_TOL_M for c in cells)]
    return {'marked_cells': len(cells), 'true_marks': len(true), 'phantom_marks': len(cells) - len(true),
            'unmapped_boxes': len(unmapped), 'unmapped_boxes_detected': detected}


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / len(xs)) if xs else math.nan


def analyse_run(run: Path, sc: dict) -> dict:
    ts = load_ts(run / 'timeseries.csv')
    res = json.loads((run / 'mission_result.json').read_text())
    gt_len = sum(math.hypot(b['gt_x'] - a['gt_x'], b['gt_y'] - a['gt_y']) for a, b in zip(ts[:-1], ts[1:]))
    ev, tc = contacts(ts)
    out = {'run': run.name, 'scenario': sc['name'], 'samples': len(ts), 'mission': res,
           'route_length_gt_m': round(gt_len, 2), 'collision_events': ev, 'contact_time_s': round(tc, 2),
           'min_clearance_m': round(min(r['clearance_m'] for r in ts), 3)}
    est = [r for r in ts if not math.isnan(r['est_x'])]
    pos_err = [math.hypot(r['est_x'] - r['gt_x'], r['est_y'] - r['gt_y']) for r in est]
    yaw_err = [abs(math.atan2(math.sin(r['est_yaw'] - r['gt_yaw']), math.cos(r['est_yaw'] - r['gt_yaw'])))
               for r in est]
    if pos_err and sc['controller'] == 'navigation':
        out['loc_err_mean_m'] = round(st.fmean(pos_err), 3)
        out['loc_err_rms_m'] = round(rms(pos_err), 3)
        out['loc_err_max_m'] = round(max(pos_err), 3)
        out['loc_err_final_m'] = round(pos_err[-1], 3)
        out['yaw_err_rms_deg'] = round(math.degrees(rms(yaw_err)), 2)
    moving = [r['cross_track_m'] for r in ts if abs(r['cmd_v']) > MOVING_V and not math.isnan(r['cross_track_m'])]
    if moving:
        out['tracking_err_rms_m'] = round(rms(moving), 3)
        out['tracking_err_p95_m'] = round(sorted(moving)[int(0.95 * (len(moving) - 1))], 3)
    if sc['controller'] == 'navigation':
        # closest approach counted only once the robot has driven DEPARTURE_M along its true path: the last waypoint
        # is the start position, which every run would otherwise "visit" at t = 0 (finding F-13)
        run_len, first = 0.0, len(ts) - 1
        for k in range(1, len(ts)):
            run_len += math.hypot(ts[k]['gt_x'] - ts[k - 1]['gt_x'], ts[k]['gt_y'] - ts[k - 1]['gt_y'])
            if run_len >= DEPARTURE_M:
                first = k
                break
        closest = [min(math.hypot(r['gt_x'] - wx, r['gt_y'] - wy) for r in ts[first:]) for wx, wy in sc['waypoints']]
        out['waypoint_closest_gt_m'] = [round(c, 3) for c in closest]
        out['waypoints_visited_gt'] = sum(c <= REACH_M for c in closest)
        out['completion_time_s'] = res.get('duration_s')
    else:
        out['completion_time_s'] = res.get('duration_s')
        out['teleop_end_error_m'] = res.get('end_position_error_m')
        out['teleop_end_heading_error_deg'] = (round(math.degrees(res['end_heading_error_rad']), 2)
                                               if 'end_heading_error_rad' in res else None)
    log = run / 'launch.log'
    over = [float(m) for m in re.findall(r'control loop overrun: ([\d.]+) s', log.read_text(errors='replace'))] \
        if log.exists() else []
    out['loop_overruns'] = len(over)
    out['loop_overrun_max_s'] = max(over) if over else 0.0
    att = run / 'start_attempts.txt'
    out['start_attempts'] = len(att.read_text().splitlines()) if att.exists() else 1
    marks = obstacle_marks(run, sc)
    if marks is not None:
        out['obstacle_layer'] = marks
        out['phantom_marks'] = marks['phantom_marks']
        out['true_marks'] = marks['true_marks']
    return out


BOUNDED = {'S1_open_inspection', 'S2_blocked_aisle', 'S3_closed_bay', 'S4_odom_fault_mcl'}


def acceptance(r: dict, sc: dict) -> list[tuple[str, str, bool]]:
    """(bound id, observed, pass) for the bounds of docs/requirements.md that apply to this run."""
    name, m = sc['name'], r['mission']
    if name not in BOUNDED:
        return []
    out = []
    loc = r.get('loc_err_rms_m', math.nan)
    out.append(('B-1', f'{loc:.3f} m', loc <= 0.10))
    expected_unreach = [5] if name == 'S3_closed_bay' else []
    must = [k for k in range(1, len(sc['waypoints']) + 1) if k not in expected_unreach]
    visited = [k for k, c in enumerate(r['waypoint_closest_gt_m'], start=1) if c <= REACH_M]
    out.append(('B-2', f'visited {visited}', all(k in visited for k in must)))
    out.append(('B-3', f"{r['collision_events']} contacts, min clearance {r['min_clearance_m']:.3f} m",
                r['collision_events'] == 0))
    if name == 'S2_blocked_aisle':
        out.append(('B-4', f"{m.get('replans')} replans, wp2 closest {r['waypoint_closest_gt_m'][1]:.3f} m",
                    (m.get('replans') or 0) >= 1 and r['waypoint_closest_gt_m'][1] <= REACH_M))
    if name == 'S3_closed_bay':
        out.append(('B-5', f"unreachable {m.get('unreachable_waypoints')}",
                    m.get('unreachable_waypoints') == [5] and 'error' not in m))
    trk = r.get('tracking_err_rms_m', math.nan)
    out.append(('B-6', f'{trk:.3f} m', trk <= 0.10))
    if name != 'S3_closed_bay':
        t = m.get('duration_s') or math.inf
        out.append(('B-7', f'{t:.1f} s', t <= 400.0))
    return out


def agg(vals):
    vals = [v for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if not vals:
        return None
    return {'mean': round(st.fmean(vals), 3), 'min': round(min(vals), 3), 'max': round(max(vals), 3), 'n': len(vals)}


def main() -> int:
    results = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'results'
    runs_dir = results / 'runs'
    summary = {'contact_threshold_m': CONTACT_M, 'reach_threshold_m': REACH_M, 'scenarios': {}}
    for sc_file in sorted(SCEN_DIR.glob('*.yaml')):
        sc = yaml.safe_load(sc_file.read_text())
        runs, missing = [], []
        for run in sorted((runs_dir / sc['name']).glob('seed_*')):
            if (run / 'mission_result.json').exists() and (run / 'timeseries.csv').exists():
                r = analyse_run(run, sc)
                r['acceptance'] = [{'bound': b, 'observed': o, 'pass': p} for b, o, p in acceptance(r, sc)]
                runs.append(r)
                (run / 'metrics.json').write_text(json.dumps(r, indent=2))
            else:
                missing.append(run.name)   # a run folder without a result is reported, never dropped silently
        if not runs and not missing:
            continue
        if not runs:
            summary['scenarios'][sc['name']] = {'description': sc['description'], 'runs': 0,
                                                'runs_without_result': missing, 'per_run': [],
                                                'acceptance_checks': 0, 'acceptance_passed': 0,
                                                'mission_success': 0}
            continue
        keys = ['route_length_gt_m', 'completion_time_s', 'collision_events', 'min_clearance_m', 'loc_err_rms_m',
                'loc_err_max_m', 'yaw_err_rms_deg', 'tracking_err_rms_m', 'waypoints_visited_gt',
                'teleop_end_error_m', 'teleop_end_heading_error_deg', 'true_marks', 'phantom_marks',
                'loc_err_final_m']
        s = {'description': sc['description'], 'expected': sc.get('expected'), 'runs': len(runs),
             'mission_success': (sum(bool(r['mission'].get('success')) for r in runs)
                                 if sc['controller'] == 'navigation' else None),
             'reached_reported': agg([r['mission'].get('reached') for r in runs]),
             'replans': agg([r['mission'].get('replans') for r in runs]),
             'emergency_stops': agg([r['mission'].get('emergency_stops') for r in runs]),
             'unreachable': [r['mission'].get('unreachable_waypoints') for r in runs]}
        for k in keys:
            a = agg([r.get(k) for r in runs])
            if a is not None:
                s[k] = a
        s['runs_without_result'] = missing
        s['start_retries'] = sum(r['start_attempts'] - 1 for r in runs)
        s['acceptance_checks'] = sum(len(r['acceptance']) for r in runs)
        s['acceptance_passed'] = sum(a['pass'] for r in runs for a in r['acceptance'])
        s['per_run'] = runs
        summary['scenarios'][sc['name']] = s
    (results / 'summary.json').write_text(json.dumps(summary, indent=2))
    write_markdown(summary, results / 'summary.md')
    print((results / 'summary.md').read_text())
    return 0


def fmt(a, nd=2):
    if a is None:
        return '-'
    if a['n'] == 1 or a['min'] == a['max']:
        return f"{a['mean']:.{nd}f}"
    return f"{a['mean']:.{nd}f} [{a['min']:.{nd}f}–{a['max']:.{nd}f}]"


def write_markdown(summary: dict, path: Path) -> None:
    try:
        src = (path.parent / 'runs').resolve().relative_to(ROOT).as_posix() + '/'
    except ValueError:
        src = 'runs/'
    L = ['# Scenario results', '',
         f'Generated by `tools/analyse_runs.py` from `{src}`. Values: mean [min–max] over the seeds. '
         'Gazebo Sim 8, ROS 2 Jazzy, container. '
         f"Contact = footprint closer than {summary['contact_threshold_m']} m to a box; visited = closest "
         f"ground-truth approach ≤ {summary['reach_threshold_m']} m.", '',
         '| Scenario | Runs | Mission success | Reached (reported) | Visited (ground truth) | Contacts | '
         'Route GT (m) | Time (s) | Loc. RMS (m) | Loc. max (m) | Tracking RMS (m) | Replans | E-stops | '
         'Bounds passed |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for name, s in summary['scenarios'].items():
        acc = f"{s['acceptance_passed']}/{s['acceptance_checks']}" if s['acceptance_checks'] else 'n/a'
        succ = f"{s['mission_success']}/{s['runs']}" if s.get('mission_success') is not None else 'n/a'
        L.append(f"| {name} | {s['runs']} | {succ} | {fmt(s.get('reached_reported'), 1)}"
                 f" | {fmt(s.get('waypoints_visited_gt'), 1)} | {fmt(s.get('collision_events'), 1)}"
                 f" | {fmt(s.get('route_length_gt_m'), 1)} | {fmt(s.get('completion_time_s'), 1)}"
                 f" | {fmt(s.get('loc_err_rms_m'), 3)} | {fmt(s.get('loc_err_max_m'), 3)}"
                 f" | {fmt(s.get('tracking_err_rms_m'), 3)} | {fmt(s.get('replans'), 1)}"
                 f" | {fmt(s.get('emergency_stops'), 1)} | {acc} |")
    retries = [(n, r['run'], r['start_attempts'] - 1) for n, s in summary['scenarios'].items()
               for r in s['per_run'] if r.get('start_attempts', 1) > 1]
    lost = [(n, m) for n, s in summary['scenarios'].items() for m in s.get('runs_without_result', [])]
    L += ['', f"Runs without a result: {', '.join(f'{n} {m}' for n, m in lost) if lost else 'none'}. "
          "Gazebo start-up crashes retried (docs/findings.md F-10): "
          + (', '.join(f'{n} {r} ({k}×)' for n, r, k in retries) if retries else 'none') + '.']
    L += ['', '## LiDAR obstacle layer (diagnostic, not an acceptance bound)', '',
          "Cells marked in the navigator's obstacle layer when the mission ended (cells cleared by a recovery are not "
          f"counted). True mark = cell centre within "
          f"{MARK_TOL_M} m of an unmapped box of the scenario; phantom = anywhere else (mostly next to mapped "
          "shelves, see docs/findings.md F-3).", '',
          '| Scenario | True marks | Phantom marks | Unmapped boxes detected |', '|---|---|---|---|']
    for name, s in summary['scenarios'].items():
        det = sorted({tuple(r['obstacle_layer']['unmapped_boxes_detected']) for r in s['per_run']
                      if 'obstacle_layer' in r})
        n_unm = s['per_run'][0].get('obstacle_layer', {}).get('unmapped_boxes', 0)
        det_txt = '; '.join(f"{len(d)}/{n_unm}" for d in det) if n_unm else 'none in world'
        L.append(f"| {name} | {fmt(s.get('true_marks'), 1)} | {fmt(s.get('phantom_marks'), 1)} | {det_txt} |")
    L += ['', '## Control-loop overruns (diagnostic, not an acceptance bound)', '',
          'Navigator warnings "control loop overrun" (a cycle that started more than 0.3 s after the previous one, '
          'wall clock; finding F-2), per run.', '', '| Scenario | Run | Overruns | Longest (s) |', '|---|---|---|---|']
    for name, s in summary['scenarios'].items():
        for r in s['per_run']:
            L.append(f"| {name} | {r['run']} | {r.get('loop_overruns', 0)} | {r.get('loop_overrun_max_s', 0.0):.2f} |")
    L += ['', '## Teleop baseline (S6)', '']
    s6 = summary['scenarios'].get('S6_teleop_baseline')
    if s6:
        L.append(f"End-point error against the nominal square: {fmt(s6.get('teleop_end_error_m'), 3)} m; "
                 f"heading error {fmt(s6.get('teleop_end_heading_error_deg'), 1)} deg; "
                 f"contacts {fmt(s6.get('collision_events'), 1)}.")
    L += ['', '## Acceptance checks per run (docs/requirements.md, B-1 to B-7)', '',
          '| Scenario | Run | Bound | Observed | Result |', '|---|---|---|---|---|']
    for name, s in summary['scenarios'].items():
        for r in s['per_run']:
            for a in r['acceptance']:
                verdict = 'PASS' if a['pass'] else 'FAIL'
                L.append(f"| {name} | {r['run']} | {a['bound']} | {a['observed']} | {verdict} |")
    L += ['', '## Per-run outcome', '',
          '| Scenario | Run | Message | Unreachable | Closest GT approach per waypoint (m) |', '|---|---|---|---|---|']
    for name, s in summary['scenarios'].items():
        for r in s['per_run']:
            m = r['mission']
            L.append(f"| {name} | {r['run']} | {m.get('message', m.get('mode', m.get('error', '')))} | "
                     f"{m.get('unreachable_waypoints', '-')} | {r.get('waypoint_closest_gt_m', '-')} |")
    path.write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
