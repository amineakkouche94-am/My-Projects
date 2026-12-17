#!/usr/bin/env python3
"""Write every number the report quotes into report/*.tex, from the recorded results (never typed by hand).

Inputs:  results/summary.json, results/evidence/topic_rates.txt, results/build/colcon_build_test.log,
         results/pytest_host.txt, results/lint.txt
Outputs: report/generated_numbers.tex (one macro per number), report/scenario_rows.tex,
         report/acceptance_rows.tex, report/marks_rows.tex

Usage: python3 tools/report_numbers.py [results_dir]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / 'report'
WORD = {'S1': 'One', 'S2': 'Two', 'S3': 'Three', 'S4': 'Four', 'S5': 'Five', 'S6': 'Six'}
SHORT = {'S1_open_inspection': 'S1 open warehouse', 'S2_blocked_aisle': 'S2 blocked aisle',
         'S3_closed_bay': 'S3 closed bay', 'S4_odom_fault_mcl': 'S4 odometry fault, MCL',
         'S5_odom_fault_dead_reckoning': 'S5 odometry fault, no MCL', 'S6_teleop_baseline': 'S6 scripted teleop'}
BOUND_TEXT = {'B-1': 'localisation RMS $\\le$ 0.10\\,m', 'B-2': 'every reachable waypoint visited',
              'B-3': 'no contact with any box', 'B-4': 'replan, and waypoint 2 still visited',
              'B-5': 'unreachable list is exactly [5]', 'B-6': 'tracking RMS $\\le$ 0.10\\,m',
              'B-7': 'mission time $\\le$ 400\\,s'}


def rng(a: dict | None, nd: int, unit: str = '') -> str:
    if not a:
        return '--'
    u = f'\\,{unit}' if unit else ''
    if a['min'] == a['max']:
        return f"{a['mean']:.{nd}f}{u}"
    return f"{a['mean']:.{nd}f}{u} ({a['min']:.{nd}f}--{a['max']:.{nd}f})"


def main() -> int:
    res = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'results'
    summ = json.loads((res / 'summary.json').read_text())
    sc = summ['scenarios']
    macros: dict[str, str] = {}
    runs_total = 0
    for name, s in sc.items():
        w = 'Sc' + WORD[name[:2]]
        runs_total += s['runs']
        pr = s['per_run']
        macros[w + 'Runs'] = str(s['runs'])
        if not pr:
            continue
        macros[w + 'Success'] = (f"{s['mission_success']}/{s['runs']}" if s.get('mission_success') is not None
                                 else 'n/a')
        macros[w + 'Time'] = f"{s['completion_time_s']['mean']:.1f}" if s.get('completion_time_s') else '--'
        macros[w + 'TimeMax'] = f"{s['completion_time_s']['max']:.1f}" if s.get('completion_time_s') else '--'
        macros[w + 'Route'] = f"{s['route_length_gt_m']['mean']:.1f}"
        macros[w + 'Contacts'] = str(sum(r['collision_events'] for r in pr))
        macros[w + 'Clear'] = f"{min(r['min_clearance_m'] for r in pr):.3f}"
        if s.get('loc_err_rms_m'):
            macros[w + 'LocRms'] = f"{s['loc_err_rms_m']['mean']:.3f}"
            macros[w + 'LocRmsMax'] = f"{s['loc_err_rms_m']['max']:.3f}"
            macros[w + 'LocMax'] = f"{s['loc_err_max_m']['max']:.3f}"
            macros[w + 'LocFinal'] = f"{s['loc_err_final_m']['mean']:.3f}"
            macros[w + 'LocFinalMax'] = f"{s['loc_err_final_m']['max']:.3f}"
        if s.get('tracking_err_rms_m'):
            macros[w + 'Trk'] = f"{s['tracking_err_rms_m']['mean']:.3f}"
            macros[w + 'TrkMax'] = f"{s['tracking_err_rms_m']['max']:.3f}"
        if s.get('replans'):
            macros[w + 'ReplansMin'] = f"{s['replans']['min']:.0f}"
            macros[w + 'ReplansMax'] = f"{s['replans']['max']:.0f}"
        if s.get('waypoints_visited_gt'):
            macros[w + 'VisitedMin'] = f"{s['waypoints_visited_gt']['min']:.0f}"
        if s.get('true_marks'):
            macros[w + 'TrueMarks'] = f"{s['true_marks']['mean']:.0f}"
            macros[w + 'PhantomMarks'] = f"{s['phantom_marks']['mean']:.0f}"
            macros[w + 'PhantomMax'] = f"{s['phantom_marks']['max']:.0f}"
        if s['acceptance_checks']:
            macros[w + 'AccPassed'] = str(s['acceptance_passed'])
            macros[w + 'AccChecks'] = str(s['acceptance_checks'])
        if s.get('teleop_end_error_m'):
            macros[w + 'EndErr'] = f"{s['teleop_end_error_m']['mean']:.2f}"
            macros[w + 'EndErrMin'] = f"{s['teleop_end_error_m']['min']:.2f}"
            macros[w + 'EndErrMax'] = f"{s['teleop_end_error_m']['max']:.2f}"
            macros[w + 'EndHead'] = f"{s['teleop_end_heading_error_deg']['mean']:.1f}"
        unr = sorted({tuple(u or []) for u in s['unreachable']})
        macros[w + 'Unreachable'] = '; '.join('[' + ', '.join(map(str, u)) + ']' for u in unr)
    macros['NRunsTotal'] = str(runs_total)
    macros['NAccPassed'] = str(sum(s['acceptance_passed'] for s in sc.values()))
    macros['NAccChecks'] = str(sum(s['acceptance_checks'] for s in sc.values()))
    macros['NStartRetries'] = str(sum(s.get('start_retries', 0) for s in sc.values()))
    macros['NRunsMissing'] = str(sum(len(s.get('runs_without_result', [])) for s in sc.values()))
    macros['NContactsTotal'] = str(sum(r['collision_events'] for s in sc.values() for r in s['per_run']))

    rates = re.findall(r'## ros2 topic hz (\S+).*\naverage rate: ([\d.]+)', (res / 'evidence' / 'topic_rates.txt')
                       .read_text())
    names = {'/scan': 'Scan', '/imu': 'Imu', '/odom': 'Odom', '/ground_truth': 'Gt', '/odometry/wheel': 'Wheel',
             '/localization/pose': 'Pose', '/cmd_vel': 'Cmd', '/clock': 'Clock', '/camera/image': 'Cam'}
    for topic, hz in rates:
        if topic in names:
            macros['Hz' + names[topic]] = f'{float(hz):.1f}'
    m = re.search(r'Summary: (\d+) tests, (\d+) errors, (\d+) failures', (res / 'build' / 'colcon_build_test.log')
                  .read_text())
    macros['NColconTests'], macros['NColconErrors'], macros['NColconFailures'] = m.groups()
    ph = res / 'pytest_host.txt'
    if ph.exists():
        macros['NHostTests'] = re.search(r'(\d+) passed', ph.read_text()).group(1)

    lines = ['% Generated by tools/report_numbers.py from results/: do not edit by hand.']
    lines += [f'\\newcommand{{\\{k}}}{{{v}}}' for k, v in sorted(macros.items())]
    (REP / 'generated_numbers.tex').write_text('\n'.join(lines) + '\n', encoding='utf-8')

    rows = []
    for name, s in sc.items():
        if not s['per_run']:
            rows.append(f"{SHORT[name]} & 0/{len(s.get('runs_without_result', []))} (no result) & & & & & & \\\\")
            continue
        loc = rng(s.get('loc_err_rms_m'), 3)
        succ = f"{s['mission_success']}/{s['runs']}" if s.get('mission_success') is not None else 'n/a'
        rows.append(f"{SHORT[name]} & {succ} & {rng(s.get('waypoints_visited_gt'), 1)} & "
                    f"{sum(r['collision_events'] for r in s['per_run'])} & {rng(s.get('completion_time_s'), 1)} & "
                    f"{rng(s.get('route_length_gt_m'), 1)} & {loc} & {rng(s.get('tracking_err_rms_m'), 3)} \\\\")
    (REP / 'scenario_rows.tex').write_text('\n'.join(rows) + '\n', encoding='utf-8')

    acc = []
    for name, s in sc.items():
        if not s['acceptance_checks']:
            continue
        bounds: dict[str, list] = {}
        for r in s['per_run']:
            for a in r['acceptance']:
                bounds.setdefault(a['bound'], []).append(a)
        for b, lst in bounds.items():
            vals = [a['observed'].replace('_', '\\_') for a in lst]
            obs = f'{vals[0]} (every run)' if len(set(vals)) == 1 else ' / '.join(vals)
            passed = sum(a['pass'] for a in lst)
            verdict = '\\statustag{pass}' if passed == len(lst) else '\\statustag{fail}'
            acc.append(f"{SHORT[name]} & {b}: {BOUND_TEXT[b]} & {obs} & {passed}/{len(lst)} {verdict} \\\\")
    (REP / 'acceptance_rows.tex').write_text('\n'.join(acc) + '\n', encoding='utf-8')

    marks = []
    for name, s in sc.items():
        if not s['per_run'] or 'obstacle_layer' not in s['per_run'][0]:
            continue
        n_unm = s['per_run'][0]['obstacle_layer']['unmapped_boxes']
        det = [len(r['obstacle_layer']['unmapped_boxes_detected']) for r in s['per_run']]
        det_txt = (f"{min(det)}/{n_unm}" if min(det) == max(det) else f"{min(det)}--{max(det)} of {n_unm}") \
            if n_unm else 'none in world'
        marks.append(f"{SHORT[name]} & {rng(s.get('true_marks'), 0)} & {rng(s.get('phantom_marks'), 0)} & "
                     f"{det_txt} \\\\")
    (REP / 'marks_rows.tex').write_text('\n'.join(marks) + '\n', encoding='utf-8')
    print(f'{len(macros)} macros, {len(rows)} scenario rows, {len(acc)} acceptance rows, {len(marks)} mark rows')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
