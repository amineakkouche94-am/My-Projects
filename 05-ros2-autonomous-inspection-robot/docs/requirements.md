# Requirements: autonomous inspection robot (simulation)

Virtual and educational. These requirements describe what the simulated robot and its software must do; every
one is checked from recorded data. The acceptance bounds below were fixed on 2026-12-12 **before** the scenario
campaign was run (only the single tuning run of S1, seed 1, had been seen). Ground truth comes from Gazebo, so the
numerical bounds are measured, not estimated. Nothing here is validated on a physical robot.

**Campaign history.** The first campaign failed bound B-3 in all three S3 runs (contacts with a mapped shelf,
finding F-7) and was stopped after S3; its data are kept in `results/campaign_v1/`. After the fixes F-7 and F-8, a
check run of S3 seed 1 still had 2 contacts (F-9, `results/check_runs/`); the second check run, with the F-9 fix, passed every
bound but came within 0.038 m of the corner, which led to the shortcut fix F-11 (no further check run). Then
**all 18 runs were repeated** with the code including F-7 to F-11 (`results/runs/`). The
bounds above were not changed at any point.

## Functional requirements

| ID | Requirement | Verified by |
|---|---|---|
| REQ-01 | The robot model is a URDF/Xacro differential-drive base with a 2D LiDAR, an IMU and a front camera, and it expands with xacro and parses as URDF. | colcon test (`xacro_expands`, `urdf_parses`), `docs/robot.md` |
| REQ-02 | The Gazebo worlds and the occupancy map come from one description; at least three obstacle configurations exist (open, blocked aisle, closed bay), and the unmapped obstacles exist only in Gazebo. | `test_worlds.py` (7 tests) |
| REQ-03 | The TF tree `map → odom → base_footprint → sensors` is complete and published while the robot runs. | `results/evidence/tf_tree.pdf`, `tf2_echo_map_base.txt` |
| REQ-04 | The robot localises on the known map from wheel odometry, IMU and LiDAR. | S1–S4 (bound B-1) |
| REQ-05 | For each waypoint, a collision-free path is planned on the map plus the obstacles seen so far; a waypoint without any path is reported unreachable and the mission continues with the next one. | S3 (B-5), unit tests |
| REQ-06 | An unmapped obstacle on the planned path is detected with the LiDAR and the robot replans around it. | S2 (B-4) |
| REQ-07 | The mission (a list of waypoints) is given through a ROS 2 action with feedback and a result (reached, unreachable, duration, distance, replans, emergency stops). | all navigation scenarios, `results/evidence/ros_graph.txt` |
| REQ-08 | At each reached waypoint the robot stops and stores a front-camera image. | `inspection_wp<k>.png` in every navigation run |
| REQ-09 | The robot does not touch any obstacle. | S1–S4 (B-3) |
| REQ-10 | With injected odometry faults (wheel scale +5 %, gyro bias 0.01 rad/s) the map-based localisation keeps the robot on its mission. | S4 (B-1, B-2, B-3) |
| REQ-11 | A dead-reckoning run with the same faults and an open-loop teleoperation baseline are recorded for comparison. | S5, S6 (informative, no pass bound) |
| REQ-12 | Each run produces: success, collisions, ground-truth route length, completion time, localisation error, tracking error. | `tools/analyse_runs.py` → `results/summary.json` |
| REQ-13 | The whole campaign builds and runs from one command in a container, and every scenario is repeated with three seeds. | `tools/run_campaign.sh`, `results/campaign.log` |

## Acceptance bounds (per run)

| ID | Quantity | Bound | Applies to |
|---|---|---|---|
| B-1 | Localisation error, RMS over the run (estimate vs ground truth, position) | ≤ 0.10 m | S1, S2, S3, S4 |
| B-2 | Waypoints really visited: closest ground-truth approach ≤ 0.30 m | all reachable waypoints (8, or 7 in S3) | S1, S2, S3, S4 |
| B-3 | Contact events (robot footprint closer than 0.01 m to a box, from ground truth) | 0 | S1, S2, S3, S4 |
| B-4 | Replans in S2 | ≥ 1, and waypoint 2 visited | S2 |
| B-5 | Waypoint 5 reported unreachable in S3, all other waypoints visited, mission ends on its own | exactly [5] | S3 |
| B-6 | Path-tracking error, RMS while moving (ground truth vs active plan) | ≤ 0.10 m | S1, S2, S3, S4 |
| B-7 | Mission completion time | ≤ 400 s simulated | S1, S2, S4 |
