#!/usr/bin/env bash
# Open a waveform dump in GTKWave on a virtual display, apply a Tcl view script and save a screenshot.
# Usage: scripts/gtkwave/capture.sh <dump.ghw|vcd> <view.tcl> <out.png> [WIDTHxHEIGHT]
set -euo pipefail
dump=$1; view=$2; out=$3; geom=${4:-1500x820}
disp=:$((90 + RANDOM % 9))
Xvfb $disp -screen 0 ${geom}x24 >/dev/null 2>&1 & xv=$!
sleep 1
DISPLAY=$disp gtkwave --rcvar "initial_window_x ${geom%x*}" --rcvar "initial_window_y ${geom#*x}" --rcvar "hide_sst on" --rcvar "initial_window_xpos 0" --rcvar "initial_window_ypos 0" -S "$view" "$dump" >/dev/null 2>&1 & gw=$!
sleep 6
DISPLAY=$disp xdotool search --sync --onlyvisible --class gtkwave windowsize %@ ${geom%x*} ${geom#*x} windowmove %@ 0 0 >/dev/null 2>&1 || true
sleep 2
DISPLAY=$disp import -window root "$out"
kill $gw $xv 2>/dev/null || true
echo "saved $out"
