from pathlib import Path
import re

def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one {label}, found {count}.")
    return source.replace(old, new, 1)

ready_path = Path(".github/workflows/build-ready/action.yml")
ready = ready_path.read_text()

# Apply NetHunter before framework hook/root patching can alter shared source files.
if "name: Apply NetHunter Wi-Fi injection patch (Linux 4.9)" not in ready:
    nethunter_step = r'''      - name: Apply NetHunter Wi-Fi injection patch (Linux 4.9)
        if: env.ENABLE_NETHUNTER == 'true'
        shell: bash
        run: |
          set -euo pipefail
          cd "$GITHUB_WORKSPACE/device_kernel"
          patch_file="patches/nethunter/kali-wifi-injection-4.9.patch"

          test -s "$patch_file" || {
            echo "::error::NetHunter is enabled, but $patch_file is missing."
            exit 1
          }

          if git apply --check "$patch_file"; then
            git apply "$patch_file"
            echo "Applied source-matched Kali Linux 4.9 Wi-Fi injection patch."
          elif git apply --reverse --check "$patch_file"; then
            echo "NetHunter Wi-Fi injection patch is already applied; skipping."
          else
            echo "::error::The NetHunter Wi-Fi injection patch does not match this source revision."
            echo "::error::Patch was not forced; inspect the failed hunk before continuing."
            exit 1
          fi

          hid_patch_file="patches/nethunter/usb-hidg-linux-4.9.patch"
          test -s "$hid_patch_file" || {
            echo "::error::NetHunter is enabled, but $hid_patch_file is missing."
            exit 1
          }
          if git apply --check "$hid_patch_file"; then
            git apply "$hid_patch_file"
            echo "Applied Linux 4.9 HID gadget diagnostics patch."
          elif git apply --reverse --check "$hid_patch_file"; then
            echo "HID gadget diagnostics patch is already applied; skipping."
          else
            echo "::error::The HID gadget patch does not match this Linux 4.9 source."
            echo "::error::Patch was not forced; inspect the failed hunk before continuing."
            exit 1
          fi
'''
    marker = "      - name: Get Kernel Arch\n"
    if ready.count(marker) != 1:
        raise SystemExit("Expected exactly one Get Kernel Arch step when inserting NetHunter patch.")
    ready = ready.replace(marker, nethunter_step + "\n" + marker, 1)

# Rootless builds must not install KernelSU.
old_ksu = "\n".join([
    "      - name: Set KernelSU",
    "        shell: bash",
    "",
])
new_ksu = "\n".join([
    "      - name: Set KernelSU",
    "        if: env.ROOT_NAME != 'Non-root'",
    "        shell: bash",
    "",
])
ready = replace_once(ready, old_ksu, new_ksu, "KernelSU setup step")

# Older framework revisions had a separate SukiSU fixed step.
# Current mainline may omit it, so guard it only when it exists.
suki_step = "      - name: SukiSU-Ultra Fixed"
if suki_step in ready:
    old_suki = "\n".join([
        "      - name: SukiSU-Ultra Fixed",
        "        shell: bash",
        "",
    ])
    new_suki = "\n".join([
        "      - name: SukiSU-Ultra Fixed",
        "        if: env.ROOT_NAME != 'Non-root'",
        "        shell: bash",
        "",
    ])
    ready = replace_once(ready, old_suki, new_suki, "upstream SukiSU fixed step")
else:
    print("No separate SukiSU fixed step in upstream build-ready; skipping legacy guard.")

# Do not append KSU configuration for Non-root builds.
old_config = "\n".join([
    "      - name: Set KSU and SUSFS for DEFCONFIG",
    "        shell: bash",
    "",
])
new_config = "\n".join([
    "      - name: Set KSU and SUSFS for DEFCONFIG",
    "        if: env.ROOT_NAME != 'Non-root'",
    "        shell: bash",
    "",
])
ready = replace_once(ready, old_config, new_config, "root config step")

# Preserve the workflow-provided KERNELSU_BRANCH instead of allowing
# the framework's BakaSU selector to overwrite it.
expression_prefix = "$" + "{{"
old_bakasu = "\n".join([
    '            elif [[ "' + expression_prefix + ' env.KERNELSU_AUTO_FORK }}" == "bakasu" ]]; then',
    '                KERNELSU_AUTHOR="Baka-SU"',
    '                KERNELSU_NAME="BakaSU"',
    '                KERNELSU_ORIGIN_BRANCH="main"',
    '                if [[ "' + expression_prefix + ' env.SUSFS_ENABLE }}" == "true" ]]; then',
    '                    KERNELSU_BRANCH="main"',
    '                else',
    '                    KERNELSU_BRANCH="main"',
    '                fi',
])
new_bakasu = "\n".join([
    '            elif [[ "' + expression_prefix + ' env.KERNELSU_AUTO_FORK }}" == "bakasu" ]]; then',
    '                KERNELSU_AUTHOR="Baka-SU"',
    '                KERNELSU_NAME="BakaSU"',
    '                KERNELSU_ORIGIN_BRANCH="main"',
    '                KERNELSU_BRANCH="${KERNELSU_BRANCH:-main}"',
])
ready = replace_once(ready, old_bakasu, new_bakasu, "BakaSU branch selector")
ready_path.write_text(ready)

# The optional SUSFS hunks below target APIs not present in this Samsung
# Linux 4.9 tree. Retain the core path/mount feature set for this build.
susfs_action_path = Path(".github/workflows/patch-susfs/action.yml")
susfs_action = susfs_action_path.read_text()
for feature in (
    "SUS_KSTAT",
    "SPOOF_CMDLINE_OR_BOOTCONFIG",
    "OPEN_REDIRECT",
    "SUS_MAP",
):
    pattern = re.compile(
        rf'(?m)^ *echo "CONFIG_KSU_SUSFS_{feature}=y" >> .*$'
    )
    susfs_action, count = pattern.subn("", susfs_action)
    if count != 1:
        raise SystemExit(
            f"Expected one optional SUSFS config line for {feature}, found {count}."
        )

# Keep KSU_SUSFS single-sourced: build-ready/action.yml writes this
# option once, while patch-susfs/action.yml is responsible for source patches.
ksu_susfs_line = re.compile(
    r'(?m)^ *echo "CONFIG_KSU_SUSFS=y" >> .*?$\n?'
)
susfs_action, count = ksu_susfs_line.subn("", susfs_action)
if count != 1:
    raise SystemExit(
        f"Expected one duplicate CONFIG_KSU_SUSFS writer in patch-susfs action, found {count}."
    )

# THREAD_INFO_IN_TASK is already enabled in the Samsung defconfig.
# Do not append a second copy from the SUSFS patch action.
thread_info_block = re.compile(
    r'(?m)^ *if grep -q "THREAD_INFO_IN_TASK" "drivers/kernelsu/Kconfig"; then\n'
    r' *echo "CONFIG_THREAD_INFO_IN_TASK=y" >> [^\n]*\n'
    r'(?:[ \t]*\n)*'
    r' *fi\n?'
)
susfs_action, count = thread_info_block.subn("", susfs_action)
if count != 1:
    raise SystemExit(
        f"Expected one THREAD_INFO_IN_TASK append block in patch-susfs action, found {count}."
    )

# Embed the Samsung 4.9 compatibility hunk in this workflow instead
# of adding a separate patch directory to the kernel source.
fixed_start = susfs_action.find("      - name: SUSFS Patch Fixed")
upload_start = susfs_action.find("      - name: Upload Build Patch Rejected Files", fixed_start)
if fixed_start < 0 or upload_start < 0:
    raise SystemExit("Could not locate the framework SUSFS fixed-patch step.")

inline_fixed_step = r'''      - name: SUSFS Patch Fixed
        if: env.SUSFS_ENABLE == 'true' && env.SUSFS_SKIP != 'true'
        shell: bash
        run: |
          set -euo pipefail
          cd "$GITHUB_WORKSPACE/device_kernel"

          if [[ "$SUSFS_PATCH_FIXED" != "inline_samsung_49_compat" ]]; then
            echo "::error::Unexpected SUSFS compatibility selector."
            exit 1
          fi

          python3 - <<'PY'
          from pathlib import Path

          path = Path("fs/namespace.c")
          source = path.read_text()

          header_block = """#ifdef CONFIG_KSU_SUSFS
          #include <linux/susfs_def.h>
          #endif // #ifdef CONFIG_KSU_SUSFS
          """
          header_marker = "#include <linux/fslog.h>\n"
          if "#include <linux/susfs_def.h>" not in source:
              if source.count(header_marker) != 1:
                  raise SystemExit("Cannot locate the Samsung fslog include for SUSFS compatibility.")
              source = source.replace(header_marker, header_block + header_marker, 1)

          mount_block = """#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT
          extern bool susfs_is_current_ksu_domain(void);
          extern struct static_key_true susfs_is_sdcard_android_data_not_decrypted;
          
          #define CL_COPY_MNT_NS BIT(25) /* used by copy_mnt_ns() */
          
          #endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT
          """
          if "CL_COPY_MNT_NS BIT(25)" not in source:
              anchor = '#include "internal.h"\n'
              if source.count(anchor) != 1:
                  raise SystemExit("Cannot locate the namespace include anchor for SUSFS compatibility.")
              source = source.replace(anchor, anchor + "\n" + mount_block, 1)

          for required in (
              "#include <linux/susfs_def.h>",
              "susfs_is_current_ksu_domain",
              "susfs_is_sdcard_android_data_not_decrypted",
              "CL_COPY_MNT_NS BIT(25)",
          ):
              if required not in source:
                  raise SystemExit(f"SUSFS compatibility adjustment missing: {required}")

          path.write_text(source)
          print("Applied inline Samsung Linux 4.9 SUSFS namespace compatibility.")
          PY

'''
# Keep rejected-hunk diagnostics in the build log, but do not publish a
# separate patch_rejected_files artifact. The kernel ZIP is the only
# artifact intended for normal successful builds.
susfs_action = susfs_action[:fixed_start] + inline_fixed_step
susfs_action_path.write_text(susfs_action)
# Keep runner setup lighter: skip optional package purging and compilation
# of Coccinelle, which is not used by this build path.
env_path = Path(".github/workflows/build-env/action.yml")
env_text = env_path.read_text()
clang_expr = "$" + "{{"
old_clang_selector = (
    'if [[ "' + clang_expr + ' env.CLANG_SOURCE }}" == *proton* ]]; then\n'
    '            echo "[+] Detected Proton Clang. Automatically Configure GCC."\n'
    '            echo "GCC_64=CROSS_COMPILE=aarch64-linux-gnu-" >> $GITHUB_ENV\n'
    '            echo "GCC_32=CROSS_COMPILE_ARM32=arm-linux-gnueabi-" >> $GITHUB_ENV'
)
new_clang_selector = (
    'if [[ "' + clang_expr + ' env.CLANG_SOURCE }}" == *proton* ]] || '
    '[[ "' + clang_expr + ' env.CLANG_SOURCE }}" == *tw3akslow/neutron-toolchain* ]]; then\n'
    '            echo "[+] Detected standalone kernel Clang toolchain; using bundled GNU binutils."\n'
    '            echo "GCC_64=CROSS_COMPILE=aarch64-linux-gnu-" >> $GITHUB_ENV\n'
    '            echo "GCC_32=CROSS_COMPILE_ARM32=$GITHUB_WORKSPACE/gcc-32/bin/arm-linux-androideabi-" >> $GITHUB_ENV'
)
env_text = replace_once(
    env_text,
    old_clang_selector,
    new_clang_selector,
    "standalone kernel Clang selector",
)
antman_probe_fix = "\n".join([
    "                python3 -c \"from pathlib import Path; p=Path('antman'); s=p.read_text(); q=chr(39); old='ldd --version | head -n1 | grep -oE '+q+'[^ ]+$'+q; new='getconf GNU_LIBC_VERSION | sed '+q+'s/glibc //'+q; assert s.count(old)==2; s=s.replace(old,new); marker='msg_warn '+chr(34)+'Host glibc'; assert s.count(marker)==1; s=s.replace(marker,'msg_info '+chr(34)+'Host glibc',1); p.write_text(s)\"",
    '                bash antman -S="$CLANG_NEUTRON_TAG"',
    "                bash antman --patch=glibc",
])
env_text = replace_once(
    env_text,
    "bash antman -S=10032024",
    antman_probe_fix,
    "Neutron Clang selector with SIGPIPE-free glibc detection and compatibility patch",
)
env_text = replace_once(
    env_text,
    "large-packages: true",
    "large-packages: false",
    "large package cleanup option",
)
env_text = replace_once(
    env_text,
    "swap-storage: true",
    "swap-storage: false",
    "empty swap-storage cleanup step",
)
env_text = replace_once(
    env_text,
    "preinstalled-runtimes: true",
    "preinstalled-runtimes: true\n          tool-cache: false",
    "deprecated tool-cache input",
)
apt_command = re.compile(r"(?m)^([ \t]*)(sudo[ \t]+)?apt(?=[ \t])")
env_text, apt_count = apt_command.subn(
    lambda match: match.group(1) + (match.group(2) or "") + "apt-get",
    env_text,
)
if apt_count == 0:
    raise SystemExit("No plain apt commands found in upstream build-env action.")
print(f"Converted {apt_count} plain apt command(s) to apt-get.")

expression_prefix = "$" + "{{"
newer_marker = 'elif [ "' + expression_prefix + ' env.SYSTEM_VERSION }}" == "newer" ]; then'
arch_marker = 'elif [ "' + expression_prefix + ' env.SYSTEM_VERSION }}" == "arch" ]; then'
section_start = env_text.index(newer_marker)
section_end = env_text.index(arch_marker, section_start)
newer_section = env_text[section_start:section_end]
coccinelle_start = newer_section.index("            # Install Coccinelle\n")
coccinelle_end = newer_section.index("            # Install Libtinfo5\n", coccinelle_start)
newer_section = (
    newer_section[:coccinelle_start]
    + "            # Coccinelle is not used by this kernel build path; skip building it.\n\n"
    + newer_section[coccinelle_end:]
)
env_text = env_text[:section_start] + newer_section + env_text[section_end:]
env_path.write_text(env_text)
# The generic upstream packer concatenates every Samsung DTB, alphabetically.
# For Galaxy M11/A11, flash only the exact SDM450 + PMI632 tree as the
# boot-image DTB section; a multi-board raw concatenation can select the wrong tree.
pack_path = Path(".github/workflows/pack-process/action.yml")
pack = pack_path.read_text()
pack_expr = "$" + "{{"
old_dtb_pack = "\n".join([
    '          elif [ "' + pack_expr + ' env.GENERATE_DTB }}" == "true" ]; then',
    '            if ls $IMAGE_DIR/dts/' + pack_expr + ' env.GENERATE_CHIP }}/*.dtb 1> /dev/null 2>&1; then',
    '                DTB_PATH="dts"',
    '            elif ls $IMAGE_DIR/dts/vendor/' + pack_expr + ' env.GENERATE_CHIP }}/*.dtb 1> /dev/null 2>&1; then',
    '                DTB_PATH="dts/vendor"',
    '            else',
    '                echo "[-] Could not found dts, abort."',
    '                false',
    '            fi',
    "",
    '            cat $IMAGE_DIR/$DTB_PATH/' + pack_expr + ' env.GENERATE_CHIP }}/*.dtb > $IMAGE_DIR/dtb',
    '            cp -fp $IMAGE_DIR/dtb tmp',
    '            echo "Generated ' + pack_expr + ' env.GENERATE_CHIP }} DTB."',
])
new_dtb_pack = "\n".join([
    '          elif [ "' + pack_expr + ' env.GENERATE_DTB }}" == "true" ]; then',
    '            target_dtb="$IMAGE_DIR/dts/samsung/sdm450-pmi632.dtb"',
    '            test -s "$target_dtb" || {',
    '              echo "::error::Required SDM450 + PMI632 DTB is missing: $target_dtb"',
    '              exit 1',
    '            }',
    "",
    '            cp -fp "$target_dtb" "$IMAGE_DIR/dtb"',
    '            cp -fp "$target_dtb" tmp/dtb',
    '            echo "Generated target device DTB: SDM450 + PMI632."',
])
pack = replace_once(pack, old_dtb_pack, new_dtb_pack, "target Samsung DTB packaging block")
pack_path.write_text(pack)
print("AnyKernel3 will package only the SDM450 + PMI632 DTB for M11/A11.")

process_path = Path(".github/workflows/build-process/action.yml")
process = process_path.read_text()
config_validation_marker = "          # KPM Detect\n"
config_validation_hook = r'''          # Validate the final Kconfig output before any kernel compilation.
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
            performance|blu_active|zzmoove) cpu_gov_upper="$(printf '%s' "$CPU_DEFAULT_GOVERNOR" | tr '[:lower:]' '[:upper:]')" ;;
            *) echo "::error::Invalid CPU governor selection: $CPU_DEFAULT_GOVERNOR"; exit 1 ;;
          esac
          sed -i -E '/^(CONFIG_CPU_FREQ_DEFAULT_GOV_(PERFORMANCE|POWERSAVE|USERSPACE|ONDEMAND|CONSERVATIVE|INTERACTIVE|SCHEDUTIL|BLU_ACTIVE|ZZMOOVE)=y|# CONFIG_CPU_FREQ_DEFAULT_GOV_(PERFORMANCE|POWERSAVE|USERSPACE|ONDEMAND|CONSERVATIVE|INTERACTIVE|SCHEDUTIL|BLU_ACTIVE|ZZMOOVE) is not set)$/d' "$config"
          printf 'CONFIG_CPU_FREQ_DEFAULT_GOV_%s=y\n' "$cpu_gov_upper" >> "$config"

          case "$CONFIG_HZ_VALUE" in
            100|250|300|1000) ;;
            *) echo "::error::Invalid CONFIG_HZ selection: $CONFIG_HZ_VALUE"; exit 1 ;;
          esac
          sed -i -E '/^(CONFIG_HZ_(100|250|300|1000)=y|# CONFIG_HZ_(100|250|300|1000) is not set|CONFIG_HZ=[0-9]+)$/d' "$config"
          printf 'CONFIG_HZ_%s=y\n' "$CONFIG_HZ_VALUE" >> "$config"

          # Recalculate derived CONFIG_HZ and normalize Kconfig selections.
          make CC="ccache clang" CLANG_TRIPLE=aarch64-linux-gnu- LD_LIBRARY_PATH="$GITHUB_WORKSPACE/clang-custom/lib64" DTC_EXT="$GITHUB_WORKSPACE/device_kernel/tools/dtc" CONFIG_BUILD_ARM64_DT_OVERLAY=y LOCALVERSION="-$KERNEL_NAME" O=out ARCH=arm64 olddefconfig

          config="$GITHUB_WORKSPACE/device_kernel/out/.config"
          require_config() {
            if ! grep -Fqx -- "$1" "$config"; then
              echo "::error::Kconfig rejected selected option: $1"
              exit 1
            fi
          }

          case "$CPU_DEFAULT_GOVERNOR" in
            performance|blu_active|zzmoove) cpu_gov_upper="$(printf '%s' "$CPU_DEFAULT_GOVERNOR" | tr '[:lower:]' '[:upper:]')" ;;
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
            cfq|noop|deadline|maple) io_upper="$(printf '%s' "$IO_DEFAULT_SCHEDULER" | tr '[:lower:]' '[:upper:]')" ;;
            *) echo "::error::Invalid I/O scheduler selection: $IO_DEFAULT_SCHEDULER"; exit 1 ;;
          esac
          require_config "CONFIG_IOSCHED_$io_upper=y"
          require_config "CONFIG_DEFAULT_$io_upper=y"
          require_config "CONFIG_DEFAULT_IOSCHED=\"$IO_DEFAULT_SCHEDULER\""
          io_count="$(grep -Ec '^CONFIG_DEFAULT_(DEADLINE|CFQ|MAPLE|NOOP)=y$' "$config" || true)"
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

          case "$OPTIMIZATION_LEVEL" in
            O2) require_config "CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y" ;;
            O3) require_config "CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE_O3=y" ;;
            *) echo "::error::Invalid optimization level: $OPTIMIZATION_LEVEL"; exit 1 ;;
          esac
          case "$LTO_MODE" in
            none)
              require_config "CONFIG_LTO_NONE=y"
              if grep -Eq '^CONFIG_(LTO_CLANG|CFI_CLANG)=y$' "$config"; then
                echo "::error::LTO or CFI is enabled although LTO was not selected."
                exit 1
              fi
              ;;
            thin|full)
              lto_symbol="CONFIG_LTO_CLANG_$(printf '%s' "$LTO_MODE" | tr '[:lower:]' '[:upper:]')"
              require_config "$lto_symbol=y"
              require_config "CONFIG_LTO_CLANG=y"
              if grep -Fqx "CONFIG_CFI_CLANG=y" "$config"; then
                echo "::error::CFI must stay disabled for the LTO option."
                exit 1
              fi
              # Fail now instead of after a long compile if the LTO link tools are missing.
              lto_missing=""
              for tool in ld.lld llvm-ar; do
                if ! command -v "$tool" >/dev/null 2>&1 && [[ ! -x "$GITHUB_WORKSPACE/clang-custom/bin/$tool" ]]; then
                  lto_missing="$lto_missing $tool"
                fi
              done
              if [[ -n "$lto_missing" ]]; then
                echo "::error::LTO needs these tools, which this toolchain setup does not provide:$lto_missing"
                echo "::error::Run again with lto=none, or choose a toolchain that ships them."
                exit 1
              fi
              ;;
            *) echo "::error::Invalid LTO selection: $LTO_MODE"; exit 1 ;;
          esac
          if [[ "$TUNE_CORTEX_A53" == "true" ]]; then
            require_config "CONFIG_ARM64_TUNE_CORTEX_A53=y"
          elif grep -Fqx "CONFIG_ARM64_TUNE_CORTEX_A53=y" "$config"; then
            echo "::error::Cortex-A53 tuning is enabled although it was not selected."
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
'''
process = replace_once(process, config_validation_marker, config_validation_hook, "post-defconfig option-validation hook")

# The upstream error-artifact step still uses upload-artifact v4 (Node 20).
# Upgrade that reference to the Node 24-compatible v7 to avoid runner warnings.
upload_v4 = re.compile(r"(?m)^([ \t]*uses:[ \t]*actions/upload-artifact)@v4(?:\.[0-9.]+)?[ \t]*$")
process, upload_v4_count = upload_v4.subn(r"\1@v7", process)
if upload_v4_count:
    print(f"Upgraded {upload_v4_count} upload-artifact v4 reference(s) to v7.")
else:
    print("No upload-artifact v4 reference found in build-process; no runtime upgrade needed.")

# The toolchain's bundled GNU ld may be too old for Ubuntu 24.04 host glibc
# (SHT_RELR/.relr.dyn). Use the runner linker for host binaries only;
# CROSS_COMPILE-prefixed GNU binutils remain responsible for target objects.
host_ld_replacements = (
    ('make CC="ccache clang"', 'make HOSTLD=/usr/bin/ld CC="ccache clang"'),
    ('make -j$(nproc --all) CC="ccache clang"', 'make -j$(nproc --all) HOSTLD=/usr/bin/ld CC="ccache clang"'),
)
for old, new in host_ld_replacements:
    count = process.count(old)
    expected = 4 if old == 'make CC="ccache clang"' else 2
    if count != expected:
        raise SystemExit(f"Expected {expected} Clang make command(s) for host-linker fix, found {count}: {old}")
    process = process.replace(old, new)

# Host utilities need the system linker, but ARM32 vDSO linking must use
# the ARM cross-linker. A plain /usr/bin/ld shim breaks -m armelf_linux_eabi.
old_clang_path = "            export PATH=$GITHUB_WORKSPACE/clang-custom/bin:$PATH\n"
new_clang_path = "\n".join([
    "            mkdir -p \"$GITHUB_WORKSPACE/host-tool-bin\"",
    "            cat > \"$GITHUB_WORKSPACE/host-tool-bin/ld\" <<'LD_WRAPPER'",
    "          #!/usr/bin/env bash",
    "          set -euo pipefail",
    "          args=(\"$@\")",
    "          for ((i=0; i<${#args[@]}; i++)); do",
    "            if [[ \"${args[i]}\" == \"-m\" && $((i+1)) -lt ${#args[@]} && \"${args[i+1]}\" == \"armelf_linux_eabi\" ]] || [[ \"${args[i]}\" == \"-marmelf_linux_eabi\" ]]; then",
    "              prefix=\"${CROSS_COMPILE_ARM32:-}\"",
    "              # Prefer ld.bfd: the ARM32 default ld may be Gold, which breaks vDSO objcopy.",
    "              for candidate in \"${prefix}ld.bfd\" \"${prefix}ld\"; do",
    "                [[ -n \"$prefix\" ]] || continue",
    "                resolved=\"$(command -v \"$candidate\" 2>/dev/null || true)\"",
    "                if [[ -n \"$resolved\" && -x \"$resolved\" && \"$resolved\" != \"$0\" ]]; then",
    "                  exec \"$resolved\" \"$@\"",
    "                fi",
    "              done",
    "              arm32_ld=\"$GITHUB_WORKSPACE/gcc-32/bin/arm-linux-androideabi-ld.bfd\"",
    "              if [[ -x \"$arm32_ld\" ]]; then exec \"$arm32_ld\" \"$@\"; fi",
    "              echo \"::error::ARM32 vDSO linking requested, but no ARM cross-linker was found.\" >&2",
    "              exit 127",
    "            fi",
    "          done",
    "          exec /usr/bin/ld \"$@\"",
    "          LD_WRAPPER",
    "            chmod +x \"$GITHUB_WORKSPACE/host-tool-bin/ld\"",
    "            export PATH=\"$GITHUB_WORKSPACE/host-tool-bin:$GITHUB_WORKSPACE/clang-custom/bin:$PATH\"",
]) + "\n"
if process.count(old_clang_path) != 1:
    raise SystemExit("Expected exactly one Clang PATH setup to fix host linker lookup.")
process = process.replace(old_clang_path, new_clang_path)
print("Host linker shim routes ARM32 emulation to CROSS_COMPILE_ARM32 and uses system ld for host tools.")

process_path.write_text(process)
print("Framework actions adjusted: rootless setup is skipped, SUSFS compatibility is inline, and selected kernel defaults are validated.")
