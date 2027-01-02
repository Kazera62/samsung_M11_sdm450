#!/usr/bin/env bash
# Step: Tune upstream actions for this kernel
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/tune-upstream-actions.py"
