#!/usr/bin/env bash
# Step: Validate SUSFS integration
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$GITHUB_WORKSPACE/device_kernel"

config="arch/arm64/configs/$DEFCONFIG_NAME"
test -s "$config" || {
  echo "::error::SUSFS defconfig is missing."
  exit 1
}
test -s fs/susfs.c || {
  echo "::error::The SUSFS core source fs/susfs.c was not installed."
  exit 1
}
test -s include/linux/susfs.h || {
  echo "::error::The SUSFS public header is missing."
  exit 1
}
grep -q 'susfs_is_current_ksu_domain' fs/namespace.c || {
  echo "::error::SUSFS mount declarations are missing."
  exit 1
}
grep -q 'susfs_alloc_non_unshare_ksu_vfsmnt' fs/namespace.c || {
  echo "::error::SUSFS mount implementation did not apply completely."
  exit 1
}
grep -q 'susfs_is_inode_sus_path' fs/namei.c || {
  echo "::error::SUSFS path-hiding implementation did not apply."
  exit 1
}
grep -Fq 'obj-$(CONFIG_KSU_SUSFS) += susfs.o' fs/Makefile || {
  echo "::error::SUSFS core is not wired into fs/Makefile."
  exit 1
}
grep -q '#include <linux/susfs_def.h>' fs/namespace.c || {
  echo "::error::Samsung Linux 4.9 SUSFS compatibility hunk did not apply."
  exit 1
}
grep -q 'CL_COPY_MNT_NS BIT(25)' fs/namespace.c || {
  echo "::error::SUSFS mount namespace flag is missing."
  exit 1
}

# The ported hunks must be in place for the optional features.
grep -q 'susfs_sus_kstat_spoof_generic_fillattr' fs/stat.c || {
  echo "::error::SUSFS kstat spoofing hunk is missing from fs/stat.c."
  exit 1
}
grep -q 'susfs_spoof_cmdline_or_bootconfig' fs/proc/cmdline.c || {
  echo "::error::SUSFS cmdline spoofing hunk is missing from fs/proc/cmdline.c."
  exit 1
}
grep -q 'susfs_open_redirect_spoof_show_map_vma_srcu' fs/proc/task_mmu.c || {
  echo "::error::SUSFS open-redirect maps hunk is missing from fs/proc/task_mmu.c."
  exit 1
}

# Enable every SUSFS feature that the KernelSU Kconfig offers. The framework may append
# a bare symbol without a value, which Kconfig ignores, so rewrite each one explicitly.
kconfig="drivers/kernelsu/Kconfig"
for feature in SUS_PATH SUS_MOUNT SUS_KSTAT SPOOF_UNAME ENABLE_LOG HIDE_KSU_SUSFS_SYMBOLS \
               SPOOF_CMDLINE_OR_BOOTCONFIG OPEN_REDIRECT SUS_MAP PRIORITY_UID_FILTER; do
  if grep -q "^config KSU_SUSFS_${feature}\$" "$kconfig"; then
    sed -i -E "/^(# )?CONFIG_KSU_SUSFS_${feature}(=| is not set\$|\$)/d" "$config"
    echo "CONFIG_KSU_SUSFS_${feature}=y" >> "$config"
  else
    echo "::warning::$kconfig does not offer KSU_SUSFS_${feature}; skipped."
  fi
done

# Manual hooks conflict with the SUSFS inline hooks.
sed -i -E '/^(# )?CONFIG_KSU_MANUAL_HOOK(=| is not set$)/d' "$config"
echo '# CONFIG_KSU_MANUAL_HOOK is not set' >> "$config"

for symbol in CONFIG_KSU=y CONFIG_KSU_SUSFS=y CONFIG_KSU_SUSFS_SUS_PATH=y CONFIG_KSU_SUSFS_SUS_MOUNT=y \
              CONFIG_KSU_SUSFS_SUS_KSTAT=y CONFIG_KSU_SUSFS_SUS_MAP=y CONFIG_KSU_SUSFS_OPEN_REDIRECT=y \
              CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG=y; do
  grep -qx "$symbol" "$config" || {
    echo "::error::Required SUSFS config missing: $symbol"
    exit 1
  }
done
if grep -q '^CONFIG_KSU_MANUAL_HOOK=y$' "$config"; then
  echo "::error::Manual hooks conflict with SUSFS inline hooks."
  exit 1
fi
python3 "$SCRIPT_DIR/susfs-validate.py"

echo "SUSFS validated: all SUSFS features enabled."
