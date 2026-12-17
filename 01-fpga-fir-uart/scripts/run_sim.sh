#!/usr/bin/env bash
# Analyse all RTL + testbenches with GHDL (VHDL-2008) and run every testbench.
# Usage: scripts/run_sim.sh [--full] [tb_name ...]
#   --full   run the exhaustive de Bruijn test over all 16,777,216 tap combinations
#            (default: quick mode, first 200,000 windows)
set -euo pipefail
cd "$(dirname "$0")/.."
GHDL=${GHDL:-ghdl}
FLAGS="--std=08 --workdir=build"
FULL=0
if [ "${1:-}" = "--full" ]; then FULL=1; shift; fi
mkdir -p build results/sim
RTL_ORDER="filter_pkg lut_da shift_register shift_reg_array adder_acc output_reg datapath control_unit \
da_processor uart_rx uart_tx uart_controller button_cond clock_div seven_seg pwm_output vga_controller top_level"
for f in $RTL_ORDER; do $GHDL -a $FLAGS "rtl/$f.vhd"; done
ALL_TBS="tb_lut_da tb_shift_register tb_da_processor tb_uart tb_peripherals tb_top_level tb_da_exhaustive"
TBS=${*:-$ALL_TBS}
for t in $ALL_TBS; do $GHDL -a $FLAGS "tb/$t.vhd"; done
status=0
for t in $TBS; do
  extra=""
  log="results/sim/$t.log"
  if [ "$t" = tb_da_exhaustive ]; then
    if [ $FULL -eq 1 ]; then log="results/sim/tb_da_exhaustive_full.log"; else extra="-gG_LIMIT=200000"; fi
  fi
  $GHDL -e $FLAGS "$t"
  start=$(date +%s)
  if $GHDL -r $FLAGS "$t" $extra --assert-level=failure > "$log" 2>&1 && grep -q TB_PASS "$log"; then
    echo "PASS  $t  ($(( $(date +%s) - start )) s)"
  else
    echo "FAIL  $t  (see $log)"; status=1
  fi
done
exit $status
