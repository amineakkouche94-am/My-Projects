#!/bin/bash
# Runs inside osrf/ros:jazzy-desktop-full (repository at /repo, X display from the host):
# one scenario with the Gazebo GUI, plus RViz2 with docker/rviz/inspection.rviz.
#   docker/views_in_container.sh <scenario> <seed>
source /opt/ros/jazzy/setup.bash
source /repo/install/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST QT_X11_NO_MITSHM=1 LIBGL_ALWAYS_SOFTWARE=1
mkdir -p /tmp/views
ros2 launch inspection_sim scenario.launch.py scenario:="$1" seed:="$2" output_dir:=/tmp/views gui:=true \
  > /tmp/views/launch.log 2>&1 &
python3 /repo/docker/rviz/scene_publisher.py "$1" > /tmp/views/scene.log 2>&1 &
sleep 8
exec rviz2 -d /repo/docker/rviz/inspection.rviz --ros-args -p use_sim_time:=true > /tmp/views/rviz.log 2>&1
