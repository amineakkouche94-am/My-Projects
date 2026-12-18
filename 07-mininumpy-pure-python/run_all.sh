#!/usr/bin/env bash
# Rebuild every result of this repository from scratch (Linux/macOS, Python >= 3.10, Matplotlib for charts).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results/demo results/benchmark results/benchmark_full
make all
make benchmark
echo "Optional: make benchmark-full (about 3 min), make report (XeLaTeX)"
