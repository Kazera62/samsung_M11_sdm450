#!/usr/bin/env bash
# Step: Use the formatted path length in the BakaSU preinit hook
set -euo pipefail
preinit_c="$GITHUB_WORKSPACE/device_kernel/drivers/kernelsu/preinit/preinit.c"
test -s "$preinit_c" || {
  echo "::error::BakaSU preinit source is missing: $preinit_c"
  exit 1
}

old='memcpy((void *)(*filename_ptr)->name, (void *)fd_path, strlen(fd_path));'
new='memcpy((void *)(*filename_ptr)->name, (void *)fd_path, len + 1);'
if grep -Fq "$old" "$preinit_c"; then
  sed -i 's/(void \*)fd_path, strlen(fd_path));/(void *)fd_path, len + 1);/' "$preinit_c"
  grep -Fq "$new" "$preinit_c"
  echo "BakaSU preinit hook now copies the path with its formatted length."
else
  echo "BakaSU preinit source differs from the expected line; leaving it unchanged."
fi
