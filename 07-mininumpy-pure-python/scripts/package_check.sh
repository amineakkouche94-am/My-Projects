#!/usr/bin/env bash
# Build a wheel, install it into a fresh virtual environment, and run the 73 tests against the installed
# package from a folder that does not contain the source tree. Also checks that NumPy is never imported.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
PY="${PY:-python3}"
echo "python: $($PY --version 2>&1)"
$PY -m pip wheel --quiet --no-deps --wheel-dir "$WORK/dist" "$ROOT"
WHEEL="$(ls "$WORK"/dist/*.whl)"
echo "wheel: $(basename "$WHEEL") ($(wc -c < "$WHEEL") bytes)"
$PY -m zipfile -l "$WHEEL" | awk 'NR>1 {print "  " $1}'
$PY -m venv --system-site-packages "$WORK/venv"
"$WORK/venv/bin/python" -m pip install --quiet --no-deps --no-index "$WHEEL"
cp -r "$ROOT/tests" "$WORK/tests"
cd "$WORK"
"$WORK/venv/bin/python" - <<'PY'
import sys, mininum
print("installed package:", mininum.__file__.replace(sys.prefix, "<venv>"), "version", mininum.__version__)
assert "site-packages" in mininum.__file__, "tests would not run against the installed wheel"
assert "numpy" not in sys.modules, "mininum imported numpy"
print("numpy imported by mininum: no")
PY
"$WORK/venv/bin/python" -m unittest discover -s tests 2>&1 | tail -3
