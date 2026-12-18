#!/usr/bin/env bash
# RTL schematic of the DA datapath, drawn by Yosys `show` (ghdl plugin) and rendered with Graphviz.
set -euo pipefail
cd "$(dirname "$0")/.."
export GHDL_PREFIX=${GHDL_PREFIX:-$(ghdl --disp-config 2>/dev/null | awk -F': ' '/^library directory/{print $2}')}
PLUGIN=${YOSYS_GHDL_PLUGIN:-ghdl}
[ -f /usr/lib/yosys/plugins/ghdl.so ] && PLUGIN=/usr/lib/yosys/plugins/ghdl.so
CORE="rtl/filter_pkg.vhd rtl/lut_da.vhd rtl/shift_register.vhd rtl/shift_reg_array.vhd rtl/adder_acc.vhd \
rtl/output_reg.vhd rtl/datapath.vhd rtl/control_unit.vhd rtl/da_processor.vhd"
mkdir -p build/synth build/schem
yosys -m "$PLUGIN" -q -p "ghdl --std=08 --workdir=build/synth $CORE -e da_processor; hierarchy -top da_processor; \
  proc; opt -purge; show -format dot -prefix build/schem/datapath -stretch datapath" >/dev/null 2>&1
dot -Tpng -Gdpi=90 build/schem/datapath.dot -o docs/figures/yosys_datapath_schematic.png
echo "docs/figures/yosys_datapath_schematic.png"
