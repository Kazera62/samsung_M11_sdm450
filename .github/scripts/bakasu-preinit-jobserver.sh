#!/usr/bin/env bash
# Step: Fix BakaSU preinit headers jobserver handling
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
runner_makefile="$GITHUB_WORKSPACE/device_kernel/drivers/kernelsu/tools/code_generation/preinit_runner/preinit_runner.mk"
test -s "$runner_makefile" || {
  echo "::error::BakaSU preinit runner Makefile was not found."
  exit 1
}
python3 "$SCRIPT_DIR/bakasu-preinit-jobserver.py" "$runner_makefile"
