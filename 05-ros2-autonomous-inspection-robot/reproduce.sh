#!/usr/bin/env bash
# Regenerate every result of this repository. Needs Docker and the osrf/ros:jazzy-desktop-full image
# (ROS 2 Jazzy + Gazebo Sim 8); the host needs python3 with numpy, pyyaml and pytest, GNU Octave
# or MATLAB (figures) and, optionally, ruff and latexmk/xelatex (report). The campaign (18 runs) took about 70 minutes on 4 vCPUs
# without a GPU (results/campaign.log).
set -euo pipefail
cd "$(dirname "$0")"
IMAGE=${IMAGE:-osrf/ros:jazzy-desktop-full}
if command -v ruff >/dev/null; then
  { echo "# ruff check src tools (ruff $(ruff --version | cut -d' ' -f2), $(date -u +%F))"; ruff check src tools; echo "exit $?"; } \
    | tee results/lint.txt
else echo "(ruff not installed: lint skipped)"; fi
{ echo "# host: python3 -m pytest -q src/inspection_navigation/test src/inspection_sim/test ($(date -u +%F))"
  python3 -m pytest -q src/inspection_navigation/test src/inspection_sim/test | tail -3; } | tee results/pytest_host.txt
python3 tools/gen_worlds.py                       # worlds + map from the YAML spec (idempotent)
tools/run_campaign.sh                             # colcon build/test + 6 scenarios x 3 seeds + analysis
if command -v octave >/dev/null; then octave --no-gui --quiet matlab/robot_figures.m; fi   # figures from the runs
docker run --rm -v "$PWD":/repo "$IMAGE" /repo/docker/capture_graph.sh   # ROS graph, TF tree, rates, versions
python3 tools/write_manifest.py
python3 tools/report_numbers.py                   # report tables/numbers from results/
if command -v latexmk >/dev/null; then (cd report && latexmk -xelatex -interaction=nonstopmode main.tex >/dev/null); fi
echo "done: results/summary.md, results/MANIFEST.md"
