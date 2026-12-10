#!/usr/bin/env bash
# Step: Use latest SUSFS patches from framework mainline
#
# The framework actions are pinned, but the SUSFS patches must stay current.
# Only the susfs_patch_to_*.patch files are taken from the newest mainline.
set -euo pipefail

git fetch --depth=1 https://github.com/JackA1ltman/NonGKI_Kernel_Build_2nd.git mainline
latest="$(git rev-parse FETCH_HEAD)"
git checkout "$latest" -- Patches/Patch/susfs_patch_to_4.9.patch

version="$(grep -m1 '^+#define SUSFS_VERSION ' Patches/Patch/susfs_patch_to_4.9.patch | cut -d '"' -f 2)"
[[ -n "$version" ]] || {
  echo "::error::Cannot read SUSFS_VERSION from the latest mainline patch."
  exit 1
}
echo "SUSFS patch: ${version} (framework mainline@${latest})"
