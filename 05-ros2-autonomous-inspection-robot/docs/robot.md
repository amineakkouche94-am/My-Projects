# Robot model: inspection_bot

A small indoor differential-drive platform, defined in
`src/inspection_description/urdf/inspection_bot.urdf.xacro`. Dimensions and masses are **assumptions** chosen for a
plausible ~6 kg inspection base; they are not taken from a commercial robot.

| Item | Value |
|---|---|
| Base | box 0.42 × 0.32 × 0.12 m, 5.0 kg, bottom 0.06 m above the floor |
| Drive wheels | 2 × cylinder r = 0.06 m, width 0.04 m, 0.4 kg, separation 0.36 m (continuous joints) |
| Casters | front and rear spheres r = 0.03 m at x = ±0.16 m, friction 0 |
| Footprint used by the planner | circle r = 0.27 m (corner radius of the base 0.26 m) + 0.05 m margin |
| Footprint used for collision checking | 0.42 × 0.40 m rectangle (base plus wheels), checked against every box of the world from ground truth |
| Drive (Gazebo `DiffDrive`) | `/cmd_vel` Twist in, `/odom` out at 30 Hz; acceleration limits 0.8 m/s², 3.0 rad/s² |
| LiDAR (`gpu_lidar`) | `lidar_link` at x = 0.08 m, z = 0.215 m; 360 samples over 360°, 10 Hz, 0.12–8 m, Gaussian noise σ = 0.01 m; `/scan` |
| IMU | `imu_link`, 50 Hz, gyro z noise σ = 0.002 rad/s; `/imu` |
| Front camera | `camera_link`, 320 × 240, horizontal FOV 1.2 rad, 2 Hz; `/camera/image` |
| Joint states | Gazebo `JointStatePublisher` → `/joint_states` → robot_state_publisher (wheel TF, capped at 20 Hz) |
| Ground truth | Gazebo `OdometryPublisher`, world frame, 20 Hz, `/ground_truth` (evaluation only) |

Speed limits used by the navigator: 0.35 m/s and 1.2 rad/s. The teleop baseline uses 0.3 m/s and 0.6 rad/s.

## Frames

`base_footprint` (on the floor, between the wheels) → `base_link` → sensors and wheels. The LiDAR sits
0.08 m ahead of the wheel axis: the localiser, the obstacle layer and the evaluation all use that offset when they
convert ranges to points.

## The world

`src/inspection_sim/worlds_src/warehouse.yaml`: a 14 × 10 m hall with 0.15 m boundary walls, three 6 m shelf
rows (x = 4, 7, 10 m) forming two aisles, a loading bay in the south-east corner closed to the north by a wall, two
pillars. Variants add boxes that exist **only in Gazebo** (not in the map):

| Variant | Unmapped boxes | Used by |
|---|---|---|
| `open` | none | S1, S4, S5, S6 |
| `blocked_aisle` | pallet 2.4 × 0.9 m across aisle 1 at y = 3.6 m | S2 |
| `closed_bay` | two crates (0.7 × 1.4 m and 0.7 × 1.9 m) across the bay entrance | S3 |

An overhead camera (evaluation only, 1200 × 800, 0.5 Hz) gives a picture of the whole hall at the start and the end
of every run (`overhead_start.png`, `overhead_end.png`).
