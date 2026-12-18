#!/usr/bin/env bash
# Regenerate every result of this repository (about 12 minutes: two real-time runs of the 18 scenarios).
# Prerequisites: tools/build_openplc.sh has been run (or OPENPLC_DIR points to a built OpenPLC v3),
# python3 with pymodbus 3.16.3 + pytest, GNU Octave (figures), tcpdump (packet capture, needs CAP_NET_RAW), node + playwright
# (HMI screenshots, optional), xelatex/latexmk (report, optional).
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if $PY -m ruff --version >/dev/null 2>&1; then $PY -m ruff check .; else echo "(ruff not installed: lint skipped)"; fi
$PY -m pytest -q | tee results/pytest.txt
$PY scripts/run_scenarios.py                     # build with OpenPLC + 18 scenarios + pcap decode
$PY scripts/run_scenarios.py --no-build --out results/repeat_run   # repeatability run, same code
$PY scripts/openplc_accept_race_check.py         # finding F-1
if command -v mbpoll >/dev/null; then $PY scripts/mbpoll_plc_check.py; fi   # libmodbus client vs PLC server
if command -v node >/dev/null && node -e "require('playwright')" 2>/dev/null; then
  $PY scripts/hmi_screenshots.py
fi
if command -v octave >/dev/null; then xvfb-run -a octave --no-gui --quiet matlab/plc_figures.m; fi
$PY scripts/write_manifest.py
$PY scripts/report_tables.py                     # report tables and numbers from results/
if command -v latexmk >/dev/null; then (cd report && latexmk -xelatex -interaction=nonstopmode main.tex >/dev/null); fi
echo "done: results/scenario_summary.md, results/MANIFEST.md"
