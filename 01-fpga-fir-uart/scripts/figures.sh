#!/usr/bin/env bash
# Report figures, all taken from the tools themselves:
#   GTKWave captures of the GHDL waveform dump, the Yosys RTL schematic and the Octave frequency response.
# Needs ghdl, gtkwave, Xvfb, xdotool, ImageMagick, yosys + ghdl plugin, graphviz and GNU Octave (or MATLAB).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/freq_table.py
ghdl -r --std=08 --workdir=build tb_da_processor -gG_OUT_CSV=build/wave_run.csv --wave=build/wave_da.ghw --stop-time=60us >/dev/null 2>&1 || true
scripts/gtkwave/capture.sh build/wave_da.ghw scripts/gtkwave/first_sample.tcl docs/figures/gtkwave_first_sample.png 1400x540
scripts/gtkwave/capture.sh build/wave_da.ghw scripts/gtkwave/two_tone.tcl docs/figures/gtkwave_two_tone.png 1400x560
scripts/schematic.sh
xvfb-run -a octave --no-gui --quiet matlab/fir_response.m
