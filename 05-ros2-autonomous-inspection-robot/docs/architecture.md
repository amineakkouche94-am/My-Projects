# Architecture

Everything runs in one Docker container (`osrf/ros:jazzy-desktop-full`: ROS 2 Jazzy, Gazebo Sim 8 "Harmonic"),
one fresh container per scenario run. Gazebo runs headless (server only, EGL software rendering for the LiDAR and
cameras).

```
                         Gazebo Sim 8 (headless)                          evaluation only
   world: warehouse_<variant>.sdf  ── robot: inspection_bot (URDF/Xacro) ─────────────┐
     DiffDrive · JointStatePublisher · gpu_lidar · IMU · camera · OdometryPublisher(GT)  │
                  │ gz-transport                                                    │
          ros_gz_bridge (config/bridge.yaml)                                         │
   /scan /imu /odom /joint_states /camera/image /clock        /cmd_vel ▲     /ground_truth /overhead/image
        │      │     │        │                                        │                 │
        │      │     │   robot_state_publisher ── /tf, /tf_static      │                 │
        ▼      ▼     ▼                                                 │                 ▼
   ┌──────────────────────────┐  TF map→odom→base_footprint   ┌────────┴──────────┐  ┌──────────────┐
   │ localizer                │──────────────────────────────▶│ navigator         │  │ metrics      │
   │  wheel + gyro odometry   │  /localization/pose           │  RunMission action │  │ timeseries   │
   │  (+ injected faults)     │  /odometry/wheel              │  A* + soft cost    │  │ plans, PNGs  │
   │  Monte Carlo localisation│                               │  pure pursuit      │  └──────────────┘
   └──────────────────────────┘                               │  LiDAR obstacle    │
                                                              │  layer, e-stop     │
                       mission (action client) ──goal/feedback/result──▶ /plan  │
                       teleop_baseline (S6 only) ──────────────────────── /cmd_vel
```

## Nodes, topics, services, actions

| Node | Subscribes | Publishes | Other interfaces |
|---|---|---|---|
| `gz_bridge` (ros_gz_bridge) | `/cmd_vel` | `/clock`, `/scan`, `/imu`, `/odom`, `/ground_truth`, `/joint_states`, `/camera/image`, `/overhead/image` | - |
| `robot_state_publisher` | `/joint_states` | `/robot_description`, `/tf` (wheels), `/tf_static` | - |
| `localizer` | `/odom`, `/imu`, `/scan` | TF `map→odom`, TF `odom→base_footprint`, `/odometry/wheel`, `/localization/pose` | parameters: mode, faults, seed |
| `navigator` | `/scan`, `/camera/image`, TF | `/cmd_vel`, `/plan` | **action server** `/run_mission` (`inspection_interfaces/action/RunMission`) |
| `mission` | - | - | action client of `/run_mission`; writes `mission_result.json` |
| `metrics` | `/ground_truth`, `/localization/pose`, `/cmd_vel`, `/plan`, `/scan`, `/overhead/image` | - | writes `timeseries.csv`, `plans.csv`, overhead PNGs |
| `teleop_baseline` (S6) | `/ground_truth` (for the report only) | `/cmd_vel` | - |
| `spawn` (ros_gz_sim create) | `/robot_description` | - | Gazebo `/world/warehouse/create` service |

Every node also exposes the standard ROS 2 parameter services (`~/get_parameters`, `~/set_parameters`, ...);
the captured graph is in `results/evidence/ros_graph.txt`. The project uses services only through these standard
interfaces and the Gazebo spawn service; the mission interface is an action because a mission is long-running and
needs feedback and cancellation.

## TF tree

`map → odom → base_footprint → base_link → {left_wheel, right_wheel, front_caster, rear_caster, lidar_link,
imu_link, camera_link}`. `map→odom` and `odom→base_footprint` come from the localiser; everything below
`base_footprint` from robot_state_publisher. Gazebo's own odometry TF is published on an unused topic so that only
the localiser defines `odom→base_footprint` (with or without injected faults). Captured tree:
`results/evidence/tf_tree.pdf`.

## Ground truth and why it is kept separate

The Gazebo OdometryPublisher system on the robot model publishes the absolute pose in the world frame as
`/ground_truth`. Only `metrics` and the teleop baseline's final report read it; no node that steers the robot does.
The map frame equals the world frame because the occupancy map is generated from the same world description as the
Gazebo worlds (`tools/gen_worlds.py`), so localisation error is measured directly as estimate minus ground truth.

## Packages

| Package | Build type | Contents |
|---|---|---|
| `inspection_interfaces` | ament_cmake (rosidl) | `action/RunMission.action` |
| `inspection_description` | ament_cmake | URDF/Xacro with Gazebo systems and sensors, description launch file; tests: xacro expands, `check_urdf` parses |
| `inspection_navigation` | ament_python | grid, planner, pursuit, MCL, evaluation helpers (pure Python + NumPy) and the five nodes; 19 unit tests |
| `inspection_sim` | ament_cmake | world spec, generated worlds and map, bridge config, scenarios, `scenario.launch.py`; test: worlds/map/scenarios consistency |
