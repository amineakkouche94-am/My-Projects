#!/bin/bash
# Build the workspace and run every scenario with several seeds, each in a fresh container.
#   tools/run_campaign.sh                 all scenarios, seeds 1 2 3
#   SEEDS="1" tools/run_campaign.sh S2_blocked_aisle
# Needs Docker and the osrf/ros:jazzy-desktop-full image (ROS 2 Jazzy + Gazebo Harmonic).
set -u
cd "$(dirname "$0")/.."
IMAGE=${IMAGE:-osrf/ros:jazzy-desktop-full}
SEEDS=${SEEDS:-"1 2 3"}
if [ $# -gt 0 ]; then SCENARIOS="$*"; else SCENARIOS=$(ls src/inspection_sim/scenarios | sed 's/\.yaml$//'); fi
mkdir -p results/build
docker run --rm -v "$PWD":/repo "$IMAGE" /repo/docker/run_in_container.sh build > results/build/colcon_build_test.log 2>&1
tail -1 results/build/colcon_build_test.log
for sc in $SCENARIOS; do
  for seed in $SEEDS; do
    start=$(date +%s)
    docker run --rm -v "$PWD":/repo "$IMAGE" /repo/docker/run_in_container.sh scenario "$sc" "$seed" 1500 >/dev/null 2>&1
    att=$(grep -c "" "results/runs/$sc/seed_$seed/start_attempts.txt" 2>/dev/null || echo 0)
    echo "$sc seed $seed: $(( $(date +%s) - start )) s wall, start attempts $att, $(tr -d '\n ' < results/runs/$sc/seed_$seed/mission_result.json 2>/dev/null | cut -c1-120)"
  done
done
python3 tools/analyse_runs.py > /dev/null && python3 tools/make_figures.py
