#!/usr/bin/env bash
# Fetch and build the OpenPLC v3 runtime at the exact commit used for the results (Linux, x86-64).
# "./install.sh docker" is OpenPLC's own container-mode install: it builds MatIEC, libmodbus, snap7 and the
# runtime core without installing a system service. It needs sudo/apt rights (build-essential, bison, flex,
# cmake, python3-venv, ...) and takes several minutes. Nothing is pushed or registered anywhere.
set -euo pipefail
cd "$(dirname "$0")/.."
COMMIT=b5d41356dab4aeadca0dd7ca64ba542f870b595d
DEST=${OPENPLC_DIR:-third_party/OpenPLC_v3}
if [ ! -d "$DEST/.git" ]; then
  mkdir -p "$(dirname "$DEST")"
  git clone https://github.com/thiagoralves/OpenPLC_v3.git "$DEST"
fi
git -C "$DEST" fetch --depth 1 origin "$COMMIT" 2>/dev/null || true
git -C "$DEST" checkout --detach "$COMMIT"
(cd "$DEST" && ./install.sh docker)
# first program build (also proves MatIEC accepts plc/tt100.st)
OPENPLC_DIR="$DEST" python3 -c "import sys; sys.path.insert(0, '.'); from tools.runtime import build; build(); print('OpenPLC runtime ready')"
