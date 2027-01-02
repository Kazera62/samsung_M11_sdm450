#!/usr/bin/env bash
# Generate the Linux 4.19 (a11q) config with the selected defaults.
# Run from the kernel source root. Needs O, and MAKE_ARGS as a string.
set -euo pipefail

read -ra make_args <<< "${MAKE_ARGS:?}"
cfg=("./scripts/config" --file "${O:?}/.config")

make "${make_args[@]}" nocturne_defconfig

"${cfg[@]}" --set-str LOCALVERSION "" --disable LOCALVERSION_AUTO

for hz in 100 250 300 1000; do "${cfg[@]}" --disable "HZ_$hz"; done
"${cfg[@]}" --enable "HZ_$CONFIG_HZ_VALUE"

# Every choice offered by the workflow is built in, as on Linux 4.9.
"${cfg[@]}" --enable CPU_FREQ_GOV_ONDEMAND --enable CRYPTO_LZ4HC

gov="${CPU_DEFAULT_GOVERNOR^^}"
for g in PERFORMANCE POWERSAVE ONDEMAND SCHEDUTIL; do "${cfg[@]}" --disable "CPU_FREQ_DEFAULT_GOV_$g"; done
"${cfg[@]}" --enable "CPU_FREQ_GOV_$gov" --enable "CPU_FREQ_DEFAULT_GOV_$gov"

tcp="${TCP_DEFAULT_CONGESTION^^}"
for t in BIC CUBIC HTCP WESTWOOD BBR RENO; do "${cfg[@]}" --disable "DEFAULT_$t"; done
[[ "$tcp" == RENO ]] || "${cfg[@]}" --enable "TCP_CONG_$tcp"
"${cfg[@]}" --enable "DEFAULT_$tcp"

"${cfg[@]}" --enable "CRYPTO_${ZRAM_COMPRESSION^^}" \
  --set-str ZRAM_DEFAULT_COMP_ALGORITHM "$ZRAM_COMPRESSION"

case "$LTO_MODE" in
  none) "${cfg[@]}" --disable LTO_CLANG --disable THINLTO --enable LTO_NONE ;;
  thin) "${cfg[@]}" --disable LTO_NONE --enable LTO_CLANG --enable THINLTO ;;
  full) "${cfg[@]}" --disable LTO_NONE --enable LTO_CLANG --disable THINLTO ;;
  *) echo "::error::Invalid LTO mode: $LTO_MODE"; exit 1 ;;
esac

make "${make_args[@]}" olddefconfig

# Kconfig silently drops values it cannot satisfy, so check the result.
expect() {
  grep -Fqx "$1" "$O/.config" || { echo "::error::Config was not applied: $1"; exit 1; }
}
expect "CONFIG_ARM64_EMBEDDED_DTB_A11Q=y"
if [[ "${ROOT_NAME:-Non-root}" != "Non-root" ]]; then
  expect "CONFIG_KSU=y"
  expect "CONFIG_KSU_SUSFS=y"
fi
expect "CONFIG_HZ=$CONFIG_HZ_VALUE"
expect "CONFIG_CPU_FREQ_DEFAULT_GOV_$gov=y"
expect "CONFIG_DEFAULT_TCP_CONG=\"$TCP_DEFAULT_CONGESTION\""
expect "CONFIG_ZRAM_DEFAULT_COMP_ALGORITHM=\"$ZRAM_COMPRESSION\""
case "$LTO_MODE" in
  none) expect "CONFIG_LTO_NONE=y" ;;
  thin) expect "CONFIG_THINLTO=y" ;;
  full) expect "CONFIG_LTO_CLANG=y"; expect "# CONFIG_THINLTO is not set" ;;
esac
