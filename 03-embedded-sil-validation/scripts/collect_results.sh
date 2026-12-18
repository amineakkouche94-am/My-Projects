#!/usr/bin/env bash
# Clean rebuild, then regenerate every file in results/, the figures and the report inputs.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf build results/scenarios results/sensitivity
mkdir -p results
make -s lib
{ gcc --version | head -1; python3 --version; python3 -c "import numpy; print('numpy', numpy.__version__)"; octave --version 2>/dev/null | head -1; } > results/toolchain.txt

python3 -m sil all --mc 200 | tee results/campaign.txt
SIL_SKIP_BUILD=1 python3 -m pytest -v tests > results/pytest.txt 2>&1 || { tail -30 results/pytest.txt; exit 1; }
tail -1 results/pytest.txt
{ echo "$ ruff check ."; ruff check . && echo "ruff: exit 0"; \
  echo "$ cppcheck shim/sil_layout.c"; cppcheck --quiet --error-exitcode=1 --enable=warning,style,performance,portability \
    --std=c11 -Ivendor/tcu_core/include shim/sil_layout.c && echo "cppcheck: exit 0"; \
  echo "$ gcc -fsyntax-only (strict warnings) on vendored core + shim"; \
  gcc -std=c11 -fsyntax-only -Wall -Wextra -Werror -Wpedantic -Wconversion -Ivendor/tcu_core/include \
    vendor/tcu_core/src/*.c shim/sil_layout.c && echo "gcc: exit 0"; } > results/lint.txt 2>&1
if command -v octave >/dev/null; then xvfb-run -a octave --no-gui --quiet matlab/sil_figures.m; fi
python3 scripts/compute_numbers.py > /dev/null
# strip the machine-specific checkout path from tool logs before they are published
sed -i "s#$(pwd)/##g; s#$(dirname "$(pwd)")/##g" results/pytest.txt results/lint.txt
python3 scripts/write_manifest.py
