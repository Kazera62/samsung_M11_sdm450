#!/usr/bin/env bash
# Step: Prepare latest SUSFS patch metadata and reject handling
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
patch_file="/tmp/Patches/Patch/susfs_patch_to_${KERNEL_VERSION}.patch"
test -s "$patch_file" || {
  echo "::error::Latest SUSFS patch is missing: $patch_file"
  exit 1
}
susfs_version="$(grep -m1 '^+#define SUSFS_VERSION ' "$patch_file" | cut -d '"' -f 2 | sed 's/^v//')"
[[ -n "$susfs_version" ]] || {
  echo "::error::Cannot detect SUSFS_VERSION from the latest mainline patch."
  exit 1
}
echo "SUSFS_VERSION=$susfs_version" >> "$GITHUB_ENV"
echo "Using SUSFS version v$susfs_version from mainline."

python3 "$SCRIPT_DIR/susfs-prepare-metadata.py"
