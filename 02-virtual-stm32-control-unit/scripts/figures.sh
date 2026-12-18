#!/usr/bin/env bash
# Figures of the README and the report:
#   octave_*.png         MATLAB/Octave plots of the QEMU captures and the plant model (matlab/plot_scenarios.m)
#   qemu_gdb_session.png QEMU + gdb-multiarch debugging session (scripts/capture/qemu_gdb_session.sh)
#   gcovr_coverage.png   gcovr HTML report of the unit tests (make coverage, scripts/capture/coverage_shot.cjs)
set -euo pipefail
cd "$(dirname "$0")/.."
xvfb-run -a octave --no-gui --quiet matlab/plot_scenarios.m
if command -v xterm >/dev/null && command -v tmux >/dev/null; then scripts/capture/qemu_gdb_session.sh; fi
if node -e "require('playwright')" 2>/dev/null; then make -s coverage >/dev/null && node scripts/capture/coverage_shot.cjs; fi
