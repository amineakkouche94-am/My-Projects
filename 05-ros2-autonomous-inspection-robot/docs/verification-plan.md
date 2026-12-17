# Verification plan

All verification runs in simulation: ROS 2 Jazzy and Gazebo Sim 8.11 in the `osrf/ros:jazzy-desktop-full`
container on a 4-vCPU machine without a GPU (Gazebo renders the LiDAR and cameras in software).

## Levels

| Level | What | Where | Count |
|---|---|---|---|
| Lint | ruff (pyflakes, pycodestyle, isort, bugbear, pyupgrade) on every Python file | `ruff.toml`, `results/lint.txt` | - |
| Unit | grid and distance field, A\* (optimality, no corner cutting, unreachable goals), line of sight and shortcut, incremental clearance = full recomputation, pure pursuit (convergence, rotate in place), MCL (convergence from a wrong guess on a simulated scan, tracking during motion) | `src/inspection_navigation/test/` (pytest, run by colcon test) | 14 |
| Package | xacro expands; `check_urdf` parses the robot | `inspection_description` CMake tests | 2 |
| Consistency | worlds vs map (rasterised SDF boxes vs PGM), variants add only unmapped boxes, every scenario waypoint reachable in the map, the pallet forces a detour of more than 5 m, the bay is enclosed in the closed-bay world | `src/inspection_sim/test/test_worlds.py` | 7 (one colcon test) |
| Build | `colcon build` + `colcon test` of the four packages in the container | `results/build/colcon_build_test.log` | 4 packages, 17 tests |
| Graph | nodes, topics with types, action server and client, topic rates, TF tree, parameters, Gazebo topics, versions, captured while S1 runs | `docker/capture_graph.sh` → `results/evidence/` | - |
| Scenario (integration) | 6 scenarios × 3 seeds, each in a fresh container, metrics from Gazebo ground truth, acceptance bounds B-1..B-7 | `tools/run_campaign.sh`, `tools/analyse_runs.py` → `results/summary.md` | 18 runs |

## Scenarios

| ID | World | Controller | Faults | Purpose | Bounds |
|---|---|---|---|---|---|
| S1 | open | navigation, MCL | none | nominal inspection loop of 8 waypoints | B-1, B-2, B-3, B-6, B-7 |
| S2 | blocked_aisle | navigation, MCL | none | unmapped pallet: LiDAR detection and replanning | + B-4 |
| S3 | closed_bay | navigation, MCL | none | unmapped crates close the bay: unreachable waypoint handling | B-1, B-2, B-3, B-5, B-6 |
| S4 | open | navigation, MCL | wheel scale +5 %, gyro bias 0.01 rad/s | localisation under odometry faults | B-1, B-2, B-3, B-6, B-7 |
| S5 | open | navigation, dead reckoning | same as S4 | what the map correction contributes | informative |
| S6 | open | scripted open-loop teleop | none | baseline without closed-loop navigation | informative |

Seeds 1, 2, 3 set the Gazebo random seed (sensor noise) and the MCL random seed. If Gazebo crashes while starting (before the mission
is sent), the runner starts that run again, at most twice, and records every attempt (F-10); a crash after the
mission started counts as a failed run.

## Metrics (tools/analyse_runs.py)

| Metric | Definition |
|---|---|
| Mission success | action result `success` (all waypoints reached as the robot believes) |
| Waypoints visited (ground truth) | closest ground-truth approach to the waypoint ≤ 0.30 m (independent of what the robot believes) |
| Contact events | transitions into "footprint (0.42 × 0.40 m rectangle at the ground-truth pose) closer than 0.01 m to any box of the world"; minimum clearance reported too |
| Route length | sum of ground-truth position steps at 10 Hz |
| Completion time | action duration in simulated seconds (from goal acceptance to result) |
| Localisation error | Euclidean distance between the localiser's estimate (`/localization/pose`) and ground truth, sampled at 10 Hz: mean, RMS, max, final; heading error RMS |
| Tracking error | distance from the ground-truth position to the active planned path (polyline), while the commanded speed is above 0.05 m/s: RMS and 95th percentile |
| Replans, emergency stops | counted by the navigator, reported in the action result |
| Obstacle-layer marks (diagnostic) | cells of the navigator's LiDAR obstacle layer at the end of the mission (`obstacles_seen.csv`): **true marks** within 0.30 m of an unmapped box of the scenario, **phantom marks** elsewhere. Added to the analysis after the first campaign runs (S1, S2) had been seen, to quantify finding F-3; it is a diagnostic, **not** an acceptance bound, and no bound was changed |

## What the scenario results can and cannot show

They show that the software stack, running as real ROS 2 nodes against a physics simulator with noisy simulated
sensors, completes the missions, and they quantify its accuracy in that simulator. They do not show performance on
real hardware: wheel slip, LiDAR artefacts (glass, black surfaces), floor irregularities, compute limits and real
timing are only partly or not at all represented (docs/limitations.md).
