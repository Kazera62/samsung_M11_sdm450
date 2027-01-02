#!/usr/bin/env bash
# Add BakaSU and SUSFS to the Linux 4.19 source. Run from the kernel source root.
# Both are always fetched at their latest revision.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
config="arch/arm64/configs/nocturne_defconfig"

curl -fsSL --retry 3 https://raw.githubusercontent.com/Baka-SU/BakaSU/refs/heads/main/kernel/setup.sh |
  bash -s main
test -f drivers/kernelsu/Kconfig

# SUSFS patch and hook script maintained for non-GKI kernels.
framework="$(mktemp -d)"
git clone -q --depth=1 --branch mainline https://github.com/JackA1ltman/NonGKI_Kernel_Build_2nd.git "$framework"
susfs_patch="$framework/Patches/Patch/susfs_patch_to_4.19.patch"
test -s "$susfs_patch"

# Hunks that do not fit are checked and placed by root-419-rejects.py.
patch -p1 --no-backup-if-mismatch < "$susfs_patch" || true
python3 "$SCRIPT_DIR/root-419-rejects.py"
cp "$framework/Patches/susfs_inline_hook_patches.sh" "$framework/hooks.sh"
bash "$framework/hooks.sh" ./

# BakaSU needs these SELinux symbols when KALLSYMS_ALL is off.
sed -i -E 's/^static (ssize_t \(\*(const )?write_op\[\]\))/\1/; s/^static (const struct file_operations (sel_handle_status_ops|sel_sidtab_hash_stats_ops))/\1/' \
  security/selinux/selinuxfs.c
sed -i -E 's/^static (int inode_doinit_with_dentry\()/\1/' security/selinux/hooks.c
sed -i -E 's/^static (void (security_dump_masked_av|context_struct_compute_av)\()/\1/' security/selinux/ss/services.c

# The preinit runner is built by its own sub-make.
runner_mk="drivers/kernelsu/tools/code_generation/preinit_runner/preinit_runner.mk"
for fix in jobserver runner-target runner-linker; do
  python3 "$SCRIPT_DIR/bakasu-preinit-$fix.py" "$runner_mk"
done
sed -i 's/(void \*)fd_path, strlen(fd_path));/(void *)fd_path, len + 1);/' \
  drivers/kernelsu/preinit/preinit.c

# Enable KernelSU with every SUSFS feature that its Kconfig offers.
{
  echo "CONFIG_KSU=y"
  echo "CONFIG_KSU_SUSFS=y"
  sed -n 's/^config \(KSU_SUSFS_[A-Z0-9_]*\)$/CONFIG_\1=y/p' drivers/kernelsu/Kconfig
} >> "$config"

susfs_version="$(sed -n 's/^#define SUSFS_VERSION "v\{0,1\}\([^"]*\)".*/\1/p' include/linux/susfs.h)"
bakasu_commit="$(git -C KernelSU rev-parse --short=8 HEAD)"
test -n "$susfs_version"
test -z "$(find . -name '*.rej' -print -quit)"
if [[ -n "${GITHUB_ENV:-}" ]]; then
  echo "SUSFS_VERSION=v$susfs_version" >> "$GITHUB_ENV"
  echo "BAKASU_COMMIT=$bakasu_commit" >> "$GITHUB_ENV"
fi
rm -rf -- "${framework:?}"
echo "BakaSU $bakasu_commit and SUSFS v$susfs_version added."
