#!/bin/bash
# Runs inside the container: starts S1 (seed 7) and, while the robot drives, records the ROS graph, rates, TF tree,
# parameters, interfaces and tool versions into results/evidence/. The run itself is cut short after the capture.
source /opt/ros/jazzy/setup.bash
source /repo/install/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
E=/repo/results/evidence
mkdir -p $E /tmp/cap
ros2 launch inspection_sim scenario.launch.py scenario:=S1_open_inspection seed:=7 output_dir:=/tmp/cap > /tmp/cap/launch.log 2>&1 &
LPID=$!
ros2 daemon start >/dev/null 2>&1; sleep 30
{
  echo "# ROS graph during scenario S1 (seed 7), captured $(date -u +%Y-%m-%dT%H:%MZ)"
  echo; echo "## ros2 node list"; ros2 node list --no-daemon --spin-time 5
  echo; echo "## ros2 topic list -t"; ros2 topic list -t --no-daemon --spin-time 5
  echo; echo "## ros2 action list -t"; ros2 action list -t
  echo; echo "## ros2 action info /run_mission"; ros2 action info /run_mission -t
  echo; echo "## ros2 topic info -v /cmd_vel"; ros2 topic info -v /cmd_vel --no-daemon --spin-time 5
  echo; echo "## ros2 service list (navigation nodes)"; ros2 service list --no-daemon --spin-time 5 | grep -E "navigator|localizer|run_mission" | head -30
} > $E/ros_graph.txt 2>&1
{
  for t in /scan /imu /odom /ground_truth /odometry/wheel /localization/pose /cmd_vel /clock /camera/image; do
    echo "## ros2 topic hz $t (8 s window, use_sim_time=false so wall-clock rates)"
    timeout 8 ros2 topic hz $t 2>&1 | tail -2
  done
} > $E/topic_rates.txt 2>&1
{
  echo "## ros2 topic echo --once /localization/pose"; timeout 5 ros2 topic echo --once /localization/pose
  echo "## ros2 topic echo --once /ground_truth --field pose.pose"; timeout 5 ros2 topic echo --once /ground_truth --field pose.pose
  echo "## ros2 topic echo --once /scan --field ranges (first 360 values)"; timeout 5 ros2 topic echo --once /scan --field ranges | head -c 1200; echo
} > $E/topic_samples.txt 2>&1
(cd $E && timeout 15 ros2 run tf2_tools view_frames -o tf_tree > /dev/null 2>&1; rm -f tf_tree.gv 2>/dev/null; ls tf_tree* >/dev/null 2>&1)
timeout 6 ros2 run tf2_ros tf2_echo map base_footprint > $E/tf2_echo_map_base.txt 2>&1
ros2 param dump /navigator > $E/params_navigator.yaml 2>&1
ros2 param dump /localizer > $E/params_localizer.yaml 2>&1
ros2 param dump /metrics > $E/params_metrics.yaml 2>&1
ros2 interface show inspection_interfaces/action/RunMission > $E/RunMission.action.txt 2>&1
gz topic -l > $E/gz_topics.txt 2>&1
timeout 6 gz topic -e -t /stats -n 1 > $E/gz_stats_sample.txt 2>&1
{
  echo "## OS"; grep PRETTY_NAME /etc/os-release
  echo "## ROS distro: $ROS_DISTRO"
  echo "## gz sim --versions"; gz sim --versions
  echo "## key packages (dpkg)"
  dpkg-query -W -f='${Package} ${Version}\n' ros-jazzy-ros-gz-sim ros-jazzy-ros-gz-bridge ros-jazzy-gz-sim-vendor \
    ros-jazzy-rclpy ros-jazzy-xacro ros-jazzy-robot-state-publisher ros-jazzy-tf2-ros ros-jazzy-rmw-fastrtps-cpp \
    python3-numpy python3-pytest 2>&1
  echo "## colcon"; colcon version-check 2>&1 | head -3
  echo "## RMW: ${RMW_IMPLEMENTATION:-default (rmw_fastrtps_cpp)}"
} > $E/environment_versions.txt 2>&1
kill -INT $LPID; sleep 8; kill -9 $LPID 2>/dev/null
cp /tmp/cap/overhead_start.png $E/overhead_camera_sample.png 2>/dev/null || true
echo "capture done"; ls $E
