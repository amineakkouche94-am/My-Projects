#!/bin/bash
# Screenshots of Gazebo Sim and RViz2 during one mission (default: S2, seed 1, the replan around the pallet).
# Needs Docker with osrf/ros:jazzy-desktop-full, a built workspace (docker/run_in_container.sh build),
# Xvfb, xdotool and ImageMagick on the host.
#   docker/capture_views.sh [scenario] [seed] [outdir]
set -u
cd "$(dirname "$0")/.."
SC=${1:-S2_blocked_aisle}; SEED=${2:-1}; OUT=${3:-docs/figures/captures}
mkdir -p "$OUT"
export DISPLAY=:77
Xvfb :77 -screen 0 1600x900x24 +extension GLX -nolisten tcp >/dev/null 2>&1 &
XPID=$!
sleep 2
docker run --rm -d --name inspection_views -e DISPLAY=:77 -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v "$PWD":/repo osrf/ros:jazzy-desktop-full /repo/docker/views_in_container.sh "$SC" "$SEED" >/dev/null
cleanup() { docker stop -t 5 inspection_views >/dev/null 2>&1; kill "$XPID" 2>/dev/null; }
trap cleanup EXIT

wait_window() {   # $1 = window name pattern
  for _ in $(seq 1 120); do
    id=$(xdotool search --onlyvisible --name "$1" 2>/dev/null | tail -1)
    [ -n "$id" ] && { echo "$id"; return 0; }
    sleep 2
  done
  return 1
}
GZ=$(wait_window "Gazebo Sim") || { echo "no Gazebo window"; exit 1; }
RV=$(wait_window "RViz") || { echo "no RViz window"; exit 1; }
for w in $GZ $RV; do xdotool windowmove "$w" 0 0 windowsize "$w" 1600 900; done
sleep 10
# Gazebo camera: above the south wall, looking north over the aisles
docker exec inspection_views bash -c 'source /opt/ros/jazzy/setup.bash; gz service -s /gui/move_to/pose \
  --reqtype gz.msgs.GUICamera --reptype gz.msgs.Boolean --timeout 3000 \
  --req "pose: {position: {x: 7.0, y: -4.0, z: 8.0}, orientation: {x: -0.3076, y: 0.3076, z: 0.6367, w: 0.6367}}"' \
  >/dev/null 2>&1
# one frame of each window every 15 s while the mission runs
for k in $(seq -w 1 "${FRAMES:-24}"); do
  sleep 15
  # no window manager on the virtual display: raise each window, then grab the screen (GL windows read back black
  # through import -window)
  xdotool windowraise "$GZ"; sleep 2; import -window root "$OUT/gazebo_$k.png"
  xdotool windowraise "$RV"; sleep 2; import -window root "$OUT/rviz_$k.png"
  docker exec inspection_views grep -c "reached" /tmp/views/launch.log 2>/dev/null | sed "s/^/frame $k: waypoints reached /"
done
docker cp inspection_views:/tmp/views "$OUT/run_logs" >/dev/null 2>&1
