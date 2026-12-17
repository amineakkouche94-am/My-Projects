#!/bin/bash
# Runs inside osrf/ros:jazzy-desktop-full with the repository mounted at /repo.
#   docker/run_in_container.sh build                     colcon build + colcon test
#   docker/run_in_container.sh scenario <name> <seed>     one scenario run -> results/runs/<name>/seed_<seed>
set -o pipefail
source /opt/ros/jazzy/setup.bash
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
cd /repo
case "$1" in
  build)
    colcon build --base-paths src --event-handlers console_direct- && source install/setup.bash && \
    colcon test --base-paths src --event-handlers console_direct- ; colcon test-result --verbose
    ;;
  scenario)
    source install/setup.bash
    out=/repo/results/runs/$2/seed_$3
    rm -f "$out"/*.csv "$out"/*.json "$out"/*.png "$out"/*.log 2>/dev/null
    mkdir -p "$out"
    export ROS_LOG_DIR=/tmp/roslog
    # Gazebo occasionally segfaults while starting (gz-transport discovery thread, before the world is loaded);
    # the robot is then never spawned and the run would hang until the timeout. Such a start-up crash, and only
    # that (Gazebo dying before the mission was sent), is retried up to twice. Every attempt is recorded in
    # start_attempts.txt and the crashed log is kept as launch_attempt<k>.log.
    rm -f "$out"/launch_attempt*.log "$out/start_attempts.txt"
    for attempt in 1 2 3; do
      rm -rf /tmp/roslog
      timeout --signal=INT --kill-after=20 "${4:-1500}" \
        ros2 launch inspection_sim scenario.launch.py scenario:="$2" seed:="$3" output_dir:="$out" > "$out/launch.log" 2>&1 &
      pid=$!
      crashed=0; code=""
      while kill -0 "$pid" 2>/dev/null; do
        if grep -q "sending mission" "$out/launch.log"; then wait "$pid"; code=$?; break; fi
        if grep -q "\[ERROR\] \[gz_sim-1\]: process has died" "$out/launch.log"; then
          crashed=1; kill -INT "$pid" 2>/dev/null; wait "$pid"; code=$?; break
        fi
        sleep 2
      done
      if [ -z "$code" ]; then wait "$pid"; code=$?; fi
      if [ "$crashed" = 1 ]; then
        echo "attempt $attempt: gz sim crashed during start-up, before the mission was sent; retried" >> "$out/start_attempts.txt"
        mv "$out/launch.log" "$out/launch_attempt$attempt.log"
        rm -f "$out"/*.csv "$out"/*.json "$out"/*.png
        continue
      fi
      echo "attempt $attempt: mission run" >> "$out/start_attempts.txt"
      break
    done
    echo "launch exit code $code" >> "$out/launch.log"
    # keep the node logs that matter (navigator, localizer, mission) next to the results
    for n in navigator localizer mission teleop_baseline spawn; do
      f=$(ls /tmp/roslog/*/launch.log 2>/dev/null | head -1)
      cat /tmp/roslog/*/"$n"-*.log > "$out/$n.log" 2>/dev/null || true
      [ -s "$out/$n.log" ] || rm -f "$out/$n.log"
    done
    ;;
  *) echo "usage: $0 build | scenario <name> <seed> [timeout_s]"; exit 2 ;;
esac
