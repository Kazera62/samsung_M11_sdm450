#!/usr/bin/env bash
# Step: Fix SUSFS Linux 4.9 allocator and kernel_read compatibility
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$GITHUB_WORKSPACE/device_kernel"

python3 "$SCRIPT_DIR/susfs-fix-linux49-compat.py"
