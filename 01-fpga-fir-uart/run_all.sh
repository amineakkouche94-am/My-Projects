#!/usr/bin/env bash
# Runs every check and regenerates all results (Linux/macOS/WSL). See README "How to run".
set -euo pipefail
cd "$(dirname "$0")"
for t in ghdl python3; do command -v $t >/dev/null || { echo "missing tool: $t"; exit 2; }; done
python3 scripts/gen_vectors.py
python3 -m pytest -q
scripts/run_sim.sh "$@"
scripts/mutation_check.sh
if command -v yosys >/dev/null; then scripts/synth.sh; else echo "yosys not found: synthesis step skipped"; fi
python3 scripts/check_xdc.py
python3 scripts/freq_table.py
if command -v gtkwave >/dev/null && command -v octave >/dev/null; then scripts/figures.sh; fi
python3 scripts/write_manifest.py
echo "All steps completed. Results in results/, figures in docs/figures/."
