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

# Explicitly disable SUSFS options whose kernel-API hunks are not ported.
sed -i -E '/^(# )?CONFIG_KSU_SUSFS_SUS_KSTAT(=| is not set$)/d' "$config"
sed -i -E '/^(# )?CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG(=| is not set$)/d' "$config"
sed -i -E '/^(# )?CONFIG_KSU_SUSFS_OPEN_REDIRECT(=| is not set$)/d' "$config"
sed -i -E '/^(# )?CONFIG_KSU_SUSFS_SUS_MAP(=| is not set$)/d' "$config"
sed -i -E '/^(# )?CONFIG_KSU_MANUAL_HOOK(=| is not set$)/d' "$config"
cat >> "$config" <<'EOF'
# CONFIG_KSU_SUSFS_SUS_KSTAT is not set
# CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG is not set
# CONFIG_KSU_SUSFS_OPEN_REDIRECT is not set
# CONFIG_KSU_SUSFS_SUS_MAP is not set
# CONFIG_KSU_MANUAL_HOOK is not set
EOF

for symbol in CONFIG_KSU=y CONFIG_KSU_SUSFS=y CONFIG_KSU_SUSFS_SUS_PATH=y CONFIG_KSU_SUSFS_SUS_MOUNT=y; do
  grep -qx "$symbol" "$config" || {
    echo "::error::Required SUSFS config missing: $symbol"
    exit 1
  }
done
if grep -qE '^CONFIG_KSU_SUSFS_(SUS_KSTAT|SPOOF_CMDLINE_OR_BOOTCONFIG|OPEN_REDIRECT|SUS_MAP)=y$' "$config"; then
  echo "::error::An unported optional SUSFS feature was enabled."
  exit 1
fi
if grep -q '^CONFIG_KSU_MANUAL_HOOK=y$' "$config"; then
  echo "::error::Manual hooks conflict with SUSFS inline hooks."
  exit 1
fi
python3 "$SCRIPT_DIR/susfs-validate.py"

echo "SUSFS core validated: path/mount hiding enabled; unported optional features disabled."
