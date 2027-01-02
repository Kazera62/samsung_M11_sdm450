#!/usr/bin/env bash
# Step: Fix SUSFS Linux 4.9 allocator and kernel_read compatibility
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$GITHUB_WORKSPACE/device_kernel"

python3 "$SCRIPT_DIR/susfs-fix-linux49-compat.py"

# The upstream SUSFS patch leaves rejected hunks in fs/stat.c, fs/proc/cmdline.c,
# fs/proc/task_mmu.c and, on older 4.9 sources, fs/notify/fdinfo.c and fs/readdir.c.
# On this Samsung 4.9 tree they are ported in the repository patch below.
ported_patch="$GITHUB_WORKSPACE/device_kernel/patches/susfs/samsung-4.9-rejected-hunks.patch"
test -s "$ported_patch" || {
  echo "::error::Ported SUSFS hunks are missing: $ported_patch"
  exit 1
}
if patch -p1 --dry-run --no-backup-if-mismatch -s < "$ported_patch" >/dev/null 2>&1; then
  patch -p1 --no-backup-if-mismatch < "$ported_patch"
  echo "Applied ported SUSFS hunks for SUS_KSTAT, SUS_MAP, OPEN_REDIRECT and SPOOF_CMDLINE."
elif patch -R -p1 --dry-run --no-backup-if-mismatch -s < "$ported_patch" >/dev/null 2>&1; then
  echo "Ported SUSFS hunks are already applied; skipping."
else
  echo "::error::The ported SUSFS hunks do not match this source revision; no edit applied."
  exit 1
fi
rm -f fs/stat.c.rej fs/proc/cmdline.c.rej fs/proc/task_mmu.c.rej fs/notify/fdinfo.c.rej fs/readdir.c.rej
