#!/usr/bin/env bash
# Step: Verify SUSFS version from the applied source
set -euo pipefail
cd "$GITHUB_WORKSPACE/device_kernel"
patch_file="/tmp/Patches/Patch/susfs_patch_to_${KERNEL_VERSION}.patch"
source_version="$(grep -m1 '^#define SUSFS_VERSION ' include/linux/susfs.h | cut -d '"' -f 2 | sed 's/^v//')"
patch_version="$(grep -m1 '^+#define SUSFS_VERSION ' "$patch_file" | cut -d '"' -f 2 | sed 's/^v//')"
if [[ -z "$source_version" || -z "$patch_version" || "$source_version" != "$patch_version" ]]; then
  echo "::error::SUSFS version mismatch: patch='$patch_version', source='$source_version'."
  exit 1
fi
echo "SUSFS_VERSION=$source_version" >> "$GITHUB_ENV"
echo "Verified applied SUSFS version: v$source_version"
