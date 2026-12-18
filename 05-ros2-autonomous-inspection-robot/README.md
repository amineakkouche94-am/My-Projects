# ros2-autonomous-inspection-robot: a ROS 2 inspection robot with its own navigation, evaluated in Gazebo

[![CI](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/05-ros2-autonomous-inspection-robot.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/05-ros2-autonomous-inspection-robot.yml)

A small differential-drive robot patrols a simulated warehouse, stops at a list of inspection points and stores a
camera image at each one. The navigation is written in this project rather than taken from Nav2:
**Monte Carlo localisation** on a known map (wheel odometry, IMU gyro, 2D LiDAR), an **A\*** planner with a
clearance cost, **pure-pursuit** path following, a **LiDAR obstacle layer** for objects that are not on the map,
with replanning, a recovery step and an emergency stop. A mission is a **ROS 2 action**. Everything runs as real
ROS 2 Jazzy nodes against **Gazebo Sim 8**, in Docker, and every run is judged against the simulator's ground
truth with acceptance bounds written down before the campaign.

Each run uses a fresh Docker container (`osrf/ros:jazzy-desktop-full`, Gazebo headless) on a 4-vCPU machine.

![RViz2 during scenario S2: map, LiDAR scan, planned path, travelled path and waypoints](docs/figures/rviz_s2_mission.png)
*RViz2 during scenario S2 (seed 1) at waypoint 2: the known map, the LiDAR scan in red (the horizontal line between
the first two shelves is the pallet that is not on the map), the plan in green, the path travelled so far in blue.
Captured with [`docker/capture_views.sh`](docker/capture_views.sh).*

## Results (from `results/`, campaign of 2026-12-12)

| Scenario | Mission | Waypoints truly visited | Contacts | Time (s) | Localisation RMS (m) | Tracking RMS (m) | Bounds |
|---|---|---|---|---|---|---|---|
| S1 open warehouse | 3/3 | 8/8 in every run | 0 | 205 (177–219) | 0.035 | 0.022 | 15/15 |
| S2 unmapped pallet across an aisle | 3/3 | 8/8 | 0 | 259 | 0.036 | 0.024 | 18/18 |
| S3 loading bay closed by unmapped crates | waypoint 5 reported unreachable, as required | 7/7 reachable | 0 (closest 0.32 m) | 189 | 0.036 | 0.027 | 15/15 |
| S4 odometry faults, map-based localisation | 3/3 | 8/8 | 0 | 218 | 0.028 | 0.023 | 15/15 |
| S5 same faults, dead reckoning only | 0/3 | 2–3 of 8 (3–4 *reported*) | 0 | 451 (252–638) | 3.57 (max 9.8) | 1.66 | no bounds |
| S6 scripted open-loop teleop, two laps | — | — | 0 | 78 | — | — | no bounds |

**63 of 63 acceptance checks pass and no run touched anything (18 runs).** That is the second campaign. The first
campaign **failed** bound B-3 in all three S3 runs (contacts with a shelf corner, F-7) and was stopped. After the
fixes F-7 to F-11, all 18 runs were repeated with the bounds unchanged.

- **Localisation matters, and only ground truth shows how much.** With +5 % wheel scale error and a 0.01 rad/s gyro
  bias, map-based localisation stays at 0.028 m RMS. Without it the estimate drifts by up to 9.8 m. The robot then
  *reports* waypoints as reached that it had not reached: waypoint 2 in all three runs (0.45–0.67 m away), waypoint 3
  in two (2.4 and 3.4 m), waypoint 4 in one (0.40 m). It also declared waypoint 5 unreachable in every run, although
  it passed within 0.3 m of it in two.
- **Known weaknesses, measured.** Replanning runs in the control thread. Under heavy false marking (S5) the loop
  stalled for up to 2.8 s, and single 0.4–0.5 s stalls occurred in S1 and S2 (L-14). A narrow passage next to the
  bay wall is closed by a few LiDAR marks, so 8 of 9 S1/S2/S4 runs take a safe 10 m detour. In S2 the pallet is
  seen before the robot plans towards it, so bound B-4 counts later replans (F-12).
- **Tests:** 26 host unit tests and the colcon build with 22 tests (0 failures) in the container.

Per-run values, every acceptance check and the obstacle-layer diagnostic: [results/summary.md](results/summary.md).
Bounds and how they were fixed: [docs/requirements.md](docs/requirements.md).

![Gazebo Sim during the same run: warehouse, shelves, unmapped pallet and robot](docs/figures/gazebo_s2_mission.png)
*Gazebo Sim 8 at the same moment: the pallet (orange) across aisle 1 exists only in the simulator, not in the map.*

![Seed 1 of each scenario: ground-truth paths, waypoints, unmapped boxes and LiDAR obstacle marks](docs/figures/octave_trajectories.png)
*Ground-truth paths of seed 1 of every scenario with the waypoints, the unmapped boxes (copper) and the cells the
robot marked from its LiDAR (black). S5 also shows the robot's own belief (orange, dashed). Plotted by
[`matlab/robot_figures.m`](matlab/robot_figures.m) from `results/runs/`.*

![Localisation error against ground truth: map-based localisation versus dead reckoning under the same faults](docs/figures/octave_localisation_error.png)

## Findings during development ([details](docs/findings.md))

- **F-1**: Gazebo's default 1 ms step published `/clock` at 1 kHz and saturated the Python nodes; a 4 ms step fixed it.
- **F-2**: the control loop froze for 3 to 9 s and the robot drove into a wall. A stack dump of every thread showed
  the planner recomputing the whole clearance map for each new obstacle cell while the LiDAR callbacks waited.
  The clearance map is now updated only around new cells (unit-tested against the full recomputation).
- **F-3**: phantom obstacles from projecting scans with the wrong pose; fixed with the scan-stamp TF lookup, a
  turning guard, decaying evidence and a recovery step. A few phantom cells remain in every run (measured).
- **F-4**: the installed package had no modules (missing `__init__.py`) while the host tests still passed.
- **F-5, F-6**: tooling. The ROS graph capture needed `--no-daemon`, and the control loop now sleeps only for the
  rest of its period.
- **F-7, F-8**: the first campaign **failed** bound B-3 in all three S3 runs (contacts with a shelf corner) and was
  stopped. The planner's escape from the inflation band let a plan cut the corner, and obstacle marks next to the
  mapped shelves had pushed the robot into that band. Both were fixed, with a regression test; data kept in
  `results/campaign_v1/`.
- **F-9**: a check run after that fix still touched the corner, this time with a plan that kept the planner's margin. Pure pursuit
  stopped turning on the spot at 57° of heading error, and the resulting arc took the robot 0.14 m off its path.
  The turn now continues down to 0.3 rad (unit test replays the case).
- **F-10**: Gazebo once segfaulted while starting. The runner restarts a run only for such a start-up crash, and
  logs every attempt.
- **F-11**: the second check run passed, but within 0.038 m of the same corner: the line-of-sight shortcut pulled
  plans onto the inflation border at corners. In 1189 test plans 4.1 % came closer than the footprint's half-diagonal.
  A straight line now has to keep the clearance of the path stretch it replaces (closest approach 0.305 m; paths
  2 % longer).
- **F-12**: B-4 (a replan in S2) passed in every run but tests less than REQ-06: the pallet is visible from
  waypoint 1, so the first plan already avoids it. Left as it is and reported; S3 shows the replan on a blocked path.
- **F-13**: the analysis counted waypoint 8 (the start pose) as visited at t = 0 in every run. Approaches now count
  only after the first metre driven. The check became stricter, and all bounds still pass.

The acceptance bounds were never changed. The final campaign reran all 18 runs with the fixed code. A held-out
scenario set is the next validation step (L-12).

## How it works

| Package | Contents |
|---|---|
| `inspection_interfaces` | `RunMission.action`: waypoints in; feedback (current waypoint, remaining distance, replans); result (reached, unreachable list, duration, distance, replans, emergency stops) |
| `inspection_description` | URDF/Xacro robot: 0.42 × 0.32 m base, two wheels, 360-sample LiDAR at 10 Hz, IMU at 50 Hz, camera at 2 Hz, Gazebo DiffDrive and a ground-truth publisher ([docs/robot.md](docs/robot.md)) |
| `inspection_navigation` | `localizer`, `navigator` (action server), `mission` (action client), `metrics` (the only node that reads ground truth), `teleop_baseline`; the algorithms are plain Python/NumPy modules with unit tests |
| `inspection_sim` | worlds and the occupancy map generated from one YAML description, bridge configuration, six scenarios, `scenario.launch.py` |

Architecture, topics, TF tree: [docs/architecture.md](docs/architecture.md). Design decisions D-1 to D-16:
[docs/design-decisions.md](docs/design-decisions.md).

## Reproduce

Needs Docker; the host needs Python 3 with NumPy, PyYAML, pytest and Matplotlib.

```bash
docker pull osrf/ros:jazzy-desktop-full
```

```bash
./reproduce.sh
```

`reproduce.sh` runs lint and the host unit tests, builds and tests the workspace in a container, runs the 18
scenario runs (about 70 minutes on 4 vCPUs), the analysis, the figures, the manifest and the report. One run only:

```bash
docker run --rm -v "$PWD":/repo osrf/ros:jazzy-desktop-full /repo/docker/run_in_container.sh build
```

```bash
docker run --rm -v "$PWD":/repo osrf/ros:jazzy-desktop-full /repo/docker/run_in_container.sh scenario S2_blocked_aisle 1
```

Host unit tests only (no ROS needed): `python3 -m pytest -q src/inspection_navigation/test src/inspection_sim/test`.

CI ([`05-ros2-autonomous-inspection-robot.yml`](../.github/workflows/05-ros2-autonomous-inspection-robot.yml)): lint, host unit tests, and the colcon build and test in the ROS container.

## Folder map

```
src/                 four ROS 2 packages (see above)
tools/               gen_worlds, run_campaign.sh, analyse_runs, report_numbers, write_manifest
matlab/              robot_figures.m: trajectory, localisation and teleop figures from the recorded runs
docker/              run_in_container.sh, capture_graph.sh (ROS graph, topic rates, TF tree, versions),
                     capture_views.sh + rviz/ (Gazebo and RViz2 screenshots of a live mission)
results/runs/        one folder per scenario and seed: timeseries.csv, plans.csv, mission_result.json,
                     metrics.json, obstacles_seen.csv, inspection images, overhead images, launch.log
results/evidence/    ROS graph, topic rates, TF tree, parameters, software versions
results/build/       colcon build and test log
docs/                requirements, architecture, robot, design decisions, verification plan, findings, design limits
report/              LaTeX report and PDF
```

## Documents

- Report (PDF): [report/main.pdf](report/main.pdf)
- [Requirements and acceptance bounds](docs/requirements.md) · [Verification plan](docs/verification-plan.md) ·
  [Design limits](docs/limitations.md) · [Findings](docs/findings.md)

## Licence

MIT (see `LICENSE`). ROS 2, Gazebo and the container image are third-party software under their own licences
and are not redistributed here.
