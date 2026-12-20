#!/usr/bin/env bash
# Runs inside device_kernel after defconfig: re-apply and validate the selected kernel defaults.
set -euo pipefail

# Validate the final Kconfig output before any kernel compilation.
config="$GITHUB_WORKSPACE/device_kernel/out/.config"
if [[ ! -s "$config" ]]; then
  echo "::error::Final kernel .config was not generated; refusing to compile."
  exit 1
fi

# Optional Kali NetHunter kernel features.
test -x ./scripts/config || {
  echo "::error::scripts/config is missing from the kernel source."
  exit 1
}

# Keep the compiled configuration embedded in every kernel image so
# post-build validation works even when NetHunter is disabled.
for symbol in IKCONFIG IKCONFIG_PROC; do
  ./scripts/config --file "$config" --enable "$symbol"
done

if [[ "${ENABLE_NETHUNTER:-false}" == "true" ]]; then
  for symbol in \
    CFG80211 MAC80211 MAC80211_RC_MINSTREL MAC80211_RC_MINSTREL_HT \
    CFG80211_INTERNAL_REGDB USB_GADGET USB_CONFIGFS \
    USB_CONFIGFS_F_HID USB_F_HID USB_CONFIGFS_MASS_STORAGE USB_G_ANDROID \
    IKCONFIG IKCONFIG_PROC \
    WLAN_VENDOR_ATH ATH9K_HTC \
    WLAN_VENDOR_REALTEK RTL_CARDS RTL8187 RTL8192CU \
    WLAN_VENDOR_RALINK RT2X00 RT2800USB; do
    ./scripts/config --file "$config" --enable "$symbol"
  done
  echo "NetHunter enabled: injection patch, mac80211, HID configfs, and USB Wi-Fi drivers requested."
else
  # Keep Android's required USB gadget/configfs functions intact.
  # Disable the optional NetHunter wireless/injection stack and HID function.
  for symbol in \
    MAC80211 MAC80211_RC_MINSTREL MAC80211_RC_MINSTREL_HT \
    USB_CONFIGFS_F_HID USB_F_HID \
    WLAN_VENDOR_ATH ATH9K_HTC \
    WLAN_VENDOR_REALTEK RTL_CARDS RTL8187 RTL8192CU \
    WLAN_VENDOR_RALINK RT2X00 RT2800USB; do
    ./scripts/config --file "$config" --disable "$symbol"
  done
  echo "NetHunter disabled: optional mac80211, injection-related USB HID, and external USB Wi-Fi drivers disabled; Android USB gadget retained."
fi

# Re-apply CPU governor and timer choices to the final output config
# after defconfig and any optional config merges.
case "$CPU_DEFAULT_GOVERNOR" in
  performance|powersave|ondemand|schedutil) cpu_gov_upper="$(printf '%s' "$CPU_DEFAULT_GOVERNOR" | tr '[:lower:]' '[:upper:]')" ;;
  *) echo "::error::Invalid CPU governor selection: $CPU_DEFAULT_GOVERNOR"; exit 1 ;;
esac
sed -i -E '/^(CONFIG_CPU_FREQ_DEFAULT_GOV_(PERFORMANCE|POWERSAVE|USERSPACE|ONDEMAND|CONSERVATIVE|INTERACTIVE|SCHEDUTIL)=y|# CONFIG_CPU_FREQ_DEFAULT_GOV_(PERFORMANCE|POWERSAVE|USERSPACE|ONDEMAND|CONSERVATIVE|INTERACTIVE|SCHEDUTIL) is not set)$/d' "$config"
printf 'CONFIG_CPU_FREQ_DEFAULT_GOV_%s=y\n' "$cpu_gov_upper" >> "$config"

case "$CONFIG_HZ_VALUE" in
  100|250|300|1000) ;;
  *) echo "::error::Invalid CONFIG_HZ selection: $CONFIG_HZ_VALUE"; exit 1 ;;
esac
sed -i -E '/^(CONFIG_HZ_(100|250|300|1000)=y|# CONFIG_HZ_(100|250|300|1000) is not set|CONFIG_HZ=[0-9]+)$/d' "$config"
printf 'CONFIG_HZ_%s=y\n' "$CONFIG_HZ_VALUE" >> "$config"

case "${LTO_MODE:-none}" in
  none) lto_symbol="LTO_NONE" ;;
  thin) lto_symbol="LTO_CLANG_THIN" ;;
  full) lto_symbol="LTO_CLANG_FULL" ;;
  *) echo "::error::Invalid LTO selection: ${LTO_MODE:-}"; exit 1 ;;
esac
sed -i -E '/^(CONFIG_(LTO|LTO_NONE|LTO_CLANG|LTO_CLANG_THIN|LTO_CLANG_FULL|THINLTO)=y|# CONFIG_(LTO|LTO_NONE|LTO_CLANG|LTO_CLANG_THIN|LTO_CLANG_FULL|THINLTO) is not set)$/d' "$config"
printf 'CONFIG_%s=y\n' "$lto_symbol" >> "$config"

case "${CC_OPTIMIZATION:-O2}" in
  O2) opt_symbol="CC_OPTIMIZE_FOR_PERFORMANCE" ;;
  O3) opt_symbol="CC_OPTIMIZE_FOR_PERFORMANCE_O3" ;;
  *) echo "::error::Invalid optimization selection: ${CC_OPTIMIZATION:-}"; exit 1 ;;
esac
sed -i -E '/^(CONFIG_CC_OPTIMIZE_FOR_(PERFORMANCE|PERFORMANCE_O3|SIZE)=y|# CONFIG_CC_OPTIMIZE_FOR_(PERFORMANCE|PERFORMANCE_O3|SIZE) is not set)$/d' "$config"
printf 'CONFIG_%s=y\n' "$opt_symbol" >> "$config"

sed -i -E '/^(CONFIG_ARM64_CORTEX_A53_TUNE=y|# CONFIG_ARM64_CORTEX_A53_TUNE is not set)$/d' "$config"
if [[ "${CORTEX_A53_TUNE:-false}" == "true" ]]; then
  echo "CONFIG_ARM64_CORTEX_A53_TUNE=y" >> "$config"
else
  echo "# CONFIG_ARM64_CORTEX_A53_TUNE is not set" >> "$config"
fi

# Recalculate derived CONFIG_HZ and normalize Kconfig selections.
make HOSTLD=/usr/bin/ld CC="ccache clang" CLANG_TRIPLE=aarch64-linux-gnu- LD_LIBRARY_PATH="$GITHUB_WORKSPACE/clang-custom/lib64" DTC_EXT="$GITHUB_WORKSPACE/device_kernel/tools/dtc" CONFIG_BUILD_ARM64_DT_OVERLAY=y LOCALVERSION="-$KERNEL_NAME" O=out ARCH=arm64 olddefconfig

config="$GITHUB_WORKSPACE/device_kernel/out/.config"
require_config() {
  if ! grep -Fqx -- "$1" "$config"; then
    echo "::error::Kconfig rejected selected option: $1"
    exit 1
  fi
}

case "$CPU_DEFAULT_GOVERNOR" in
  performance|powersave|ondemand|schedutil) cpu_gov_upper="$(printf '%s' "$CPU_DEFAULT_GOVERNOR" | tr '[:lower:]' '[:upper:]')" ;;
  *) echo "::error::Invalid CPU governor selection: $CPU_DEFAULT_GOVERNOR"; exit 1 ;;
esac
require_config "CONFIG_CPU_FREQ_GOV_$cpu_gov_upper=y"
require_config "CONFIG_CPU_FREQ_DEFAULT_GOV_$cpu_gov_upper=y"
cpu_gov_count="$(grep -Ec '^CONFIG_CPU_FREQ_DEFAULT_GOV_[A-Z0-9_]+=y$' "$config" || true)"
if [[ "$cpu_gov_count" != "1" ]]; then
  echo "::error::Expected exactly one enabled default CPU governor, found $cpu_gov_count."
  exit 1
fi

case "$IO_DEFAULT_SCHEDULER" in
  cfq|noop|deadline) io_upper="$(printf '%s' "$IO_DEFAULT_SCHEDULER" | tr '[:lower:]' '[:upper:]')" ;;
  *) echo "::error::Invalid I/O scheduler selection: $IO_DEFAULT_SCHEDULER"; exit 1 ;;
esac
require_config "CONFIG_IOSCHED_$io_upper=y"
require_config "CONFIG_DEFAULT_$io_upper=y"
require_config "CONFIG_DEFAULT_IOSCHED=\"$IO_DEFAULT_SCHEDULER\""
io_count="$(grep -Ec '^CONFIG_DEFAULT_(DEADLINE|CFQ|NOOP)=y$' "$config" || true)"
if [[ "$io_count" != "1" ]]; then
  echo "::error::Expected exactly one default I/O scheduler, found $io_count."
  exit 1
fi

case "$TCP_DEFAULT_CONGESTION" in
  bic|cubic|htcp|hybla|vegas|veno|westwood|dctcp|cdg|bbr|reno) tcp_lower="$TCP_DEFAULT_CONGESTION"; tcp_upper="$(printf '%s' "$tcp_lower" | tr '[:lower:]' '[:upper:]')" ;;
  *) echo "::error::Invalid TCP congestion selection: $TCP_DEFAULT_CONGESTION"; exit 1 ;;
esac
if [[ "$tcp_lower" != "reno" ]]; then
  require_config "CONFIG_TCP_CONG_$tcp_upper=y"
fi
require_config "CONFIG_DEFAULT_$tcp_upper=y"
require_config "CONFIG_DEFAULT_TCP_CONG=\"$tcp_lower\""
tcp_count="$(grep -Ec '^CONFIG_DEFAULT_(BIC|CUBIC|HTCP|HYBLA|VEGAS|VENO|WESTWOOD|DCTCP|CDG|BBR|RENO)=y$' "$config" || true)"
if [[ "$tcp_count" != "1" ]]; then
  echo "::error::Expected exactly one default TCP congestion algorithm, found $tcp_count."
  exit 1
fi

case "$CONFIG_HZ_VALUE" in
  100|250|300|1000) ;;
  *) echo "::error::Invalid CONFIG_HZ selection: $CONFIG_HZ_VALUE"; exit 1 ;;
esac
require_config "CONFIG_HZ_$CONFIG_HZ_VALUE=y"
require_config "CONFIG_HZ=$CONFIG_HZ_VALUE"
hz_count="$(grep -Ec '^CONFIG_HZ_[0-9]+=y$' "$config" || true)"
if [[ "$hz_count" != "1" ]]; then
  echo "::error::Expected exactly one enabled CONFIG_HZ choice, found $hz_count."
  exit 1
fi

require_config "CONFIG_$lto_symbol=y"
lto_count="$(grep -Ec '^CONFIG_LTO_(NONE|CLANG_THIN|CLANG_FULL)=y$' "$config" || true)"
if [[ "$lto_count" != "1" ]]; then
  echo "::error::Expected exactly one enabled LTO choice, found $lto_count."
  exit 1
fi
case "${LTO_MODE:-none}" in
  none)
    if grep -Eq '^CONFIG_(LTO_CLANG|THINLTO)=y$' "$config"; then
      echo "::error::LTO is disabled but the final config still enables it."
      exit 1
    fi
    ;;
  thin)
    require_config "CONFIG_LTO_CLANG=y"
    require_config "CONFIG_THINLTO=y"
    ;;
  full)
    require_config "CONFIG_LTO_CLANG=y"
    if grep -Fqx "CONFIG_THINLTO=y" "$config"; then
      echo "::error::Full LTO selected but ThinLTO is enabled in the final config."
      exit 1
    fi
    ;;
esac

require_config "CONFIG_$opt_symbol=y"
if [[ "${CORTEX_A53_TUNE:-false}" == "true" ]]; then
  require_config "CONFIG_ARM64_CORTEX_A53_TUNE=y"
elif grep -Fqx "CONFIG_ARM64_CORTEX_A53_TUNE=y" "$config"; then
  echo "::error::Cortex-A53 tuning is disabled but the final config still enables it."
  exit 1
fi

if [[ "${ENABLE_NETHUNTER:-false}" == "true" ]]; then
  for symbol in \
    CONFIG_CFG80211=y \
    CONFIG_MAC80211=y \
    CONFIG_MAC80211_HAS_RC=y \
    CONFIG_MAC80211_RC_MINSTREL_HT=y \
    CONFIG_CFG80211_INTERNAL_REGDB=y \
    CONFIG_USB_GADGET=y \
    CONFIG_USB_CONFIGFS=y \
    CONFIG_USB_CONFIGFS_F_HID=y \
    CONFIG_USB_F_HID=y \
    CONFIG_USB_CONFIGFS_MASS_STORAGE=y \
    CONFIG_USB_G_ANDROID=y \
    CONFIG_IKCONFIG=y \
    CONFIG_IKCONFIG_PROC=y \
    CONFIG_WLAN_VENDOR_ATH=y \
    CONFIG_ATH9K_HTC=y \
    CONFIG_WLAN_VENDOR_REALTEK=y \
    CONFIG_RTL_CARDS=y \
    CONFIG_RTL8187=y \
    CONFIG_RTL8192CU=y \
    CONFIG_WLAN_VENDOR_RALINK=y \
    CONFIG_RT2X00=y \
    CONFIG_RT2800USB=y; do
    require_config "$symbol"
  done
  echo "NetHunter kernel options validated: mac80211 injection, USB HID/configfs, and selected USB Wi-Fi drivers."
  grep -E '^CONFIG_(MAC80211|USB_CONFIGFS_F_HID|USB_F_HID|IKCONFIG|IKCONFIG_PROC)=y$' "$config"
else
  for symbol in \
    CONFIG_MAC80211 CONFIG_MAC80211_RC_MINSTREL CONFIG_MAC80211_RC_MINSTREL_HT \
    CONFIG_USB_CONFIGFS_F_HID CONFIG_USB_F_HID \
    CONFIG_WLAN_VENDOR_ATH CONFIG_ATH9K_HTC \
    CONFIG_WLAN_VENDOR_REALTEK CONFIG_RTL_CARDS CONFIG_RTL8187 CONFIG_RTL8192CU \
    CONFIG_WLAN_VENDOR_RALINK CONFIG_RT2X00 CONFIG_RT2800USB; do
    if grep -Fqx "$symbol=y" "$config"; then
      echo "::error::NetHunter-disabled build unexpectedly enabled $symbol."
      exit 1
    fi
  done
  echo "NetHunter-disabled configuration validated; Android USB gadget support remains enabled."
fi

case "$ZRAM_COMPRESSION" in
  lzo|lz4|lz4hc|zstd) zram_upper="$(printf '%s' "$ZRAM_COMPRESSION" | tr '[:lower:]' '[:upper:]')" ;;
  *) echo "::error::Invalid zRAM compression selection: $ZRAM_COMPRESSION"; exit 1 ;;
esac
require_config "CONFIG_ZRAM=y"
require_config "CONFIG_CRYPTO_$zram_upper=y"
zram_driver="$GITHUB_WORKSPACE/device_kernel/drivers/block/zram/zram_drv.c"
if ! grep -Fqx "static const char *default_compressor = \"$ZRAM_COMPRESSION\";" "$zram_driver"; then
  echo "::error::Selected zRAM compressor was not retained in zram_drv.c."
  exit 1
fi
compression_count="$(grep -Ec '^static const char [*]default_compressor = "(lzo|lz4|lz4hc|zstd)";$' "$zram_driver" || true)"
if [[ "$compression_count" != "1" ]]; then
  echo "::error::Expected exactly one supported zRAM default compressor declaration, found $compression_count."
  exit 1
fi

echo "Kernel default selections validated against out/.config and zram_drv.c."
# KPM Detect
