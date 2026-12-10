#!/usr/bin/env bash
# Step: Fix BakaSU preinit runner target architecture
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
runner_mk="$GITHUB_WORKSPACE/device_kernel/drivers/kernelsu/tools/code_generation/preinit_runner/preinit_runner.mk"
test -s "$runner_mk" || {
  echo "::error::BakaSU preinit runner Makefile is missing: $runner_mk"
  exit 1
}

python3 "$SCRIPT_DIR/bakasu-preinit-runner-target.py" "$runner_mk"
