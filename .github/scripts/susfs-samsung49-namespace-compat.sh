#!/usr/bin/env bash
# Inline replacement for the rejected fs/namespace.c SUSFS hunks on Samsung 4.9.
set -euo pipefail
cd "$GITHUB_WORKSPACE/device_kernel"

if [[ "${SUSFS_PATCH_FIXED:-}" != "inline_samsung_49_compat" ]]; then
  echo "::error::Unexpected SUSFS compatibility selector."
  exit 1
fi

python3 "$(dirname "${BASH_SOURCE[0]}")/susfs-samsung49-namespace-compat.py"
