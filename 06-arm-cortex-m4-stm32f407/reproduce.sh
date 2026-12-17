#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for t in arm-none-eabi-gcc qemu-system-arm gcc python3; do command -v $t >/dev/null || { echo "missing tool: $t"; exit 2; }; done
make all
