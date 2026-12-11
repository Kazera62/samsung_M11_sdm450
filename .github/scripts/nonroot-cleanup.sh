#!/usr/bin/env bash
# Step: Ensure Non-root build has no root integration
set -euo pipefail
cd "$GITHUB_WORKSPACE/device_kernel"

# Defense in depth: remove any residual KSU source/config wiring
# before kernel configuration, so Non-root output contains no KSU.
rm -rf drivers/kernelsu KernelSU KernelSU-Next

sed -i -E \
  '/^[[:space:]]*obj-\$\(CONFIG_KSU\)[[:space:]]*\+=[[:space:]]*kernelsu\/[[:space:]]*$/d' \
  drivers/Makefile
sed -i -E \
  '/^[[:space:]]*source[[:space:]]+"drivers\/kernelsu\/Kconfig"[[:space:]]*$/d' \
  drivers/Kconfig

config="arch/arm64/configs/$DEFCONFIG_NAME"
sed -i -E '/^(# )?CONFIG_KSU(_[A-Z0-9_]+)?(=| is not set$)/d' "$config"

if grep -nE 'drivers/kernelsu|CONFIG_KSU|KernelSU' \
  drivers/Makefile drivers/Kconfig "$config"; then
  echo "::error::KernelSU references remain in the Non-root build configuration."
  exit 1
fi

echo "Non-root cleanup passed: no KernelSU integration remains."
