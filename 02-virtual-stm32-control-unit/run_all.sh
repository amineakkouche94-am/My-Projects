#!/usr/bin/env bash
# One command to rebuild and re-verify everything; see README "How to run".
set -euo pipefail
cd "$(dirname "$0")"
./scripts/collect_results.sh
