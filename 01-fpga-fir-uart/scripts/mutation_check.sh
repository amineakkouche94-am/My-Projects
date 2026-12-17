#!/usr/bin/env bash
# Mutation sanity check: inject deliberate faults into copies of the RTL and confirm
# that the testbenches detect each one (a testbench that cannot fail proves nothing).
# Each mutant is built in its own GHDL work directory under build/mutants/<id>.
set -uo pipefail
cd "$(dirname "$0")/.."
GHDL=${GHDL:-ghdl}
OUT=results/sim/mutation_check.txt
RTL_ORDER="filter_pkg lut_da shift_register shift_reg_array adder_acc output_reg datapath control_unit \
da_processor uart_rx uart_tx uart_controller button_cond clock_div seven_seg pwm_output vga_controller top_level"

# id | file | sed expression | testbench expected to catch it
MUTANTS=(
  "M1|adder_acc.vhd|s/s <= s - sp_in;/s <= s + sp_in;/|tb_da_processor"
  "M2|adder_acc.vhd|s/s <= shift_right(s, 1);/s <= signed(shift_right(unsigned(s), 1));/|tb_da_processor"
  "M3|filter_pkg.vhd|s/to_signed(107, ACC_WIDTH)/to_signed(106, ACC_WIDTH)/|tb_lut_da"
  "M4|datapath.vhd|s/zm <= '1' when bit_cnt = B - 1 else '0';/zm <= '1' when bit_cnt = B - 2 else '0';/|tb_da_processor"
  "M5|uart_controller.vhd|s/(rx_data(5) xor '1')/rx_data(5)/|tb_top_level"
  "M6|uart_tx.vhd|s/CLKS_PER_BIT - 1/CLKS_PER_BIT - 2/|tb_uart"
)

{
echo "Mutation check $(date -u +%Y-%m-%dT%H:%MZ) — GHDL $($GHDL --version | head -1)"
echo "id  file                 testbench         result"
} > "$OUT"
killed=0; total=0
for m in "${MUTANTS[@]}"; do
  IFS='|' read -r id file expr tb <<< "$m"
  total=$((total + 1))
  d="build/mutants/$id"; mkdir -p "$d/rtl" "$d/work"
  cp rtl/*.vhd "$d/rtl/"
  sed -i "$expr" "$d/rtl/$file"
  if cmp -s "rtl/$file" "$d/rtl/$file"; then
    printf "%-3s %-20s %-17s %s\n" "$id" "$file" "$tb" "NOT_APPLIED (pattern not found)" >> "$OUT"; continue
  fi
  ok=1
  for f in $RTL_ORDER; do $GHDL -a --std=08 --workdir="$d/work" "$d/rtl/$f.vhd" 2>>"$d/build.log" || ok=0; done
  $GHDL -a --std=08 --workdir="$d/work" "tb/$tb.vhd" 2>>"$d/build.log" || ok=0
  if [ $ok -eq 0 ]; then
    printf "%-3s %-20s %-17s %s\n" "$id" "$file" "$tb" "KILLED (does not compile)" >> "$OUT"; killed=$((killed + 1)); continue
  fi
  # no separate "ghdl -e": with the mcode backend elaboration opens the testbench's
  # output files using the default generic values (it would truncate results/sim/*.csv);
  # "ghdl -r" elaborates on its own with the overridden generics.
  # mutant outputs (CSV files) go to the mutant directory, never to results/sim
  gen=""
  [ "$tb" = tb_da_processor ] && gen="-gG_OUT_CSV=$d/da_rtl_outputs_mutant.csv"
  timeout 600 $GHDL -r --std=08 --workdir="$d/work" "$tb" $gen --assert-level=failure > "$d/run.log" 2>&1
  if grep -q TB_PASS "$d/run.log"; then
    printf "%-3s %-20s %-17s %s\n" "$id" "$file" "$tb" "SURVIVED" >> "$OUT"
  else
    printf "%-3s %-20s %-17s %s\n" "$id" "$file" "$tb" "KILLED ($(grep -o 'TB_FAIL[^"]*' "$d/run.log" | head -1 | cut -c1-40))" >> "$OUT"
    killed=$((killed + 1))
  fi
done
echo "killed $killed / $total" >> "$OUT"
cat "$OUT"
[ "$killed" -eq "$total" ]
