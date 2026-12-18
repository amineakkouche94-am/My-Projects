#!/usr/bin/env bash
# Rebuild everything and regenerate every file in results/ (used by `make results` and reproduce.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p results/host results/qemu results/build results/analysis

make -s clean
make -s host fw
cp build/fw/tcu_qemu.memory.txt build/fw/tcu_f407.memory.txt build/fw/tcu_qemu.size.txt build/fw/tcu_f407.size.txt \
   build/fw/tcu_core_cm4.size.txt results/build/
arm-none-eabi-gcc --version | head -1 > results/build/toolchain.txt
qemu-system-arm --version | head -1 >> results/build/toolchain.txt
gcc --version | head -1 >> results/build/toolchain.txt

# host simulation of every scripted scenario (UART stream + plant truth)
for s in $(./build/host/tcu_sim --list | awk '$1 != "interactive" {print $1}'); do
  ./build/host/tcu_sim "$s" --truth "results/host/$s.truth.csv" > "results/host/$s.uart.txt" 2> "results/host/$s.summary.txt"
done

# C unit tests, coverage, static analysis
./build/host/unit_tests > results/unit_tests.txt
make -s coverage > /dev/null
cp build/cov/coverage_summary.txt build/cov/coverage_lines.txt build/cov/coverage.txt results/analysis/
make -s lint > results/analysis/lint.txt 2>&1 && echo "lint: exit 0 (clang-tidy, cppcheck, gcc -fanalyzer, clang-format)" >> results/analysis/lint.txt
{ clang-tidy --version | head -2; cppcheck --version; clang-format --version; } > results/analysis/tool_versions.txt

# QEMU scenarios + build checks (pytest writes results/qemu/*)
TCU_SKIP_BUILD=1 python3 -m pytest -v tests > results/pytest.txt 2>&1 || { tail -30 results/pytest.txt; exit 1; }
tail -1 results/pytest.txt

python3 scripts/compute_metrics.py > /dev/null
python3 scripts/stack_report.py > /dev/null
if command -v octave >/dev/null; then scripts/figures.sh; fi
# strip the machine-specific checkout path from tool logs before they are published
sed -i "s#$(pwd)/##g; s#$(dirname "$(pwd)")/##g" results/pytest.txt results/analysis/lint.txt
python3 scripts/write_manifest.py
