#!/usr/bin/env python3
"""Adapt the upstream NonGKI_Kernel_Build_2nd composite actions for this kernel.

Written for the refactored upstream layout (4-space step indentation, shell
variables instead of ``${{ env.X }}``).  Every edit is an exact-match
replacement that must hit exactly once, so an upstream layout change fails
loudly here instead of producing a silently wrong build.

Larger bodies live next to this file as scripts and are called through
``$CI_SCRIPTS`` (set by the workflow).
"""
import re
from pathlib import Path

WF = Path(".github/workflows")


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one {label}, found {count}.")
    return text.replace(old, new, 1)


def sub_exact(text, pattern, repl, label, expected):
    text, count = re.subn(pattern, repl, text)
    if count != expected:
        raise SystemExit(f"Expected {expected} x {label}, found {count}.")
    return text


def guard_step(text, step_name, label):
    """Add `if: env.ROOT_NAME != 'Non-root'` to a step that has no `if:` yet."""
    old = f"    - name: {step_name}\n      shell: bash\n"
    new = (
        f"    - name: {step_name}\n"
        "      if: env.ROOT_NAME != 'Non-root'\n"
        "      shell: bash\n"
    )
    return replace_once(text, old, new, label)


# ---------------------------------------------------------------- build-ready
path = WF / "build-ready/action.yml"
ready = path.read_text()

# NetHunter is applied before root/hook patching can touch shared source files.
if "Apply NetHunter Wi-Fi injection patch (Linux 4.9)" in ready:
    raise SystemExit("NetHunter step already present; action was tuned twice.")
nethunter_step = (
    "    - name: Apply NetHunter Wi-Fi injection patch (Linux 4.9)\n"
    "      if: env.ENABLE_NETHUNTER == 'true'\n"
    "      shell: bash\n"
    "      run: bash \"$CI_SCRIPTS/nethunter-patches.sh\"\n"
    "\n"
)
ready = replace_once(
    ready, "    - name: Get Kernel Arch\n", nethunter_step + "    - name: Get Kernel Arch\n",
    "Get Kernel Arch step",
)

# Non-root builds must not install KernelSU or write its configuration.
ready = guard_step(ready, "Set KernelSU", "Set KernelSU step")
ready = replace_once(
    ready,
    "    - name: KPM Function Support\n      if: env.KPM_ENABLE == 'true'\n",
    "    - name: KPM Function Support\n"
    "      if: env.KPM_ENABLE == 'true' && env.ROOT_NAME != 'Non-root'\n",
    "KPM Function Support step",
)
ready = guard_step(ready, "Set KSU and SUSFS for DEFCONFIG", "root config step")
path.write_text(ready)

# ---------------------------------------------------------------- patch-susfs
path = WF / "patch-susfs/action.yml"
susfs = path.read_text()

# KSU_SUSFS is written once by build-ready; THREAD_INFO_IN_TASK is already
# enabled in the Samsung defconfig. All other SUSFS options stay enabled.
susfs = sub_exact(
    susfs,
    r'(?m)^ *echo "CONFIG_KSU_SUSFS=y" >> .*\n',
    "",
    "duplicate CONFIG_KSU_SUSFS writer",
    1,
)
susfs = sub_exact(
    susfs,
    r'(?m)^ *if grep -q "THREAD_INFO_IN_TASK" "drivers/kernelsu/Kconfig"; then\n'
    r'(?:.*\n){0,3}? *fi\n',
    "",
    "THREAD_INFO_IN_TASK append block",
    1,
)

# Samsung 4.9 compatibility for the hunks the stock patch cannot place is
# applied by a local script instead of a framework patch directory. The
# framework's rejected-file artifact step is dropped (diagnostics stay in log).
fixed_start = susfs.index("      - name: SUSFS Patch Fixed\n")
if susfs.count("      - name: SUSFS Patch Fixed\n") != 1:
    raise SystemExit("Expected exactly one SUSFS Patch Fixed step.")
if "      - name: Upload Build Patch Rejected Files\n" not in susfs[fixed_start:]:
    raise SystemExit("Upload Build Patch Rejected Files step not found after fixed step.")
inline_step = (
    "      - name: SUSFS Patch Fixed\n"
    "        if: env.SUSFS_ENABLE == 'true' && env.SUSFS_SKIP != 'true'\n"
    "        shell: bash\n"
    "        run: bash \"$CI_SCRIPTS/susfs-samsung49-namespace-compat.sh\"\n"
)
susfs = susfs[:fixed_start] + inline_step
path.write_text(susfs)

# ------------------------------------------------------------------ build-env
path = WF / "build-env/action.yml"
env = path.read_text()

# Free-disk-space: keep large packages/swap, drop the deprecated tool-cache input.
env = replace_once(env, "        large-packages: true\n", "        large-packages: false\n", "large-packages option")
env = replace_once(
    env,
    "        swap-storage: true\n",
    "        swap-storage: false\n        tool-cache: false\n",
    "swap-storage option",
)

# apt -> apt-get (stable CLI for scripts).
env = sub_exact(
    env, r"(?<![\w-])apt(?=[ \t]+(?:install|update|upgrade)\b)", "apt-get",
    "plain apt command", len(re.findall(r"(?<![\w-])apt(?=[ \t]+(?:install|update|upgrade)\b)", env)),
)

# The AOSP prebuilts repository holds many Clang releases. Fetch only the
# directory named by CLANG_AOSP_DIR instead of cloning every release.
aosp_old = (
    "            *android.googlesource.com*)\n"
    "              git clone \"$url\" -b \"$branch\" \"$tmp_dest\" --depth=1\n"
    "              rm -rf \"$tmp_dest/.git\"\n"
    "              local subdir\n"
    "              subdir=$(find \"$tmp_dest\" -maxdepth 1 -type d -name 'clang-r*' | head -n 1 || true)\n"
    "              if [ -n \"$subdir\" ]; then\n"
    "                mv \"$subdir\"/* \"$tmp_dest/\"\n"
    "              fi\n"
    "              ;;\n"
)
aosp_new = (
    "            *android.googlesource.com*)\n"
    "              git clone \"$url\" -b \"$branch\" \"$tmp_dest\" --depth=1 --filter=blob:none --sparse\n"
    "              git -C \"$tmp_dest\" sparse-checkout set \"${CLANG_AOSP_DIR:?CLANG_AOSP_DIR is not set}\"\n"
    "              rm -rf \"$tmp_dest/.git\"\n"
    "              test -d \"$tmp_dest/$CLANG_AOSP_DIR\" || { echo \"::error::$CLANG_AOSP_DIR not found in $branch\"; return 1; }\n"
    "              cp -a \"$tmp_dest/$CLANG_AOSP_DIR/.\" \"$tmp_dest/\"\n"
    "              rm -rf \"$tmp_dest/$CLANG_AOSP_DIR\"\n"
    "              ;;\n"
)
env = replace_once(env, aosp_old, aosp_new, "AOSP Clang fetch case")

# Coccinelle is not used by this kernel; do not build it from source.
env = replace_once(
    env,
    "        build_coccinelle() {\n          echo \"::group::[+] Starting build coccinelle...\"\n",
    "        build_coccinelle() {\n          echo \"[+] Coccinelle is not used by this kernel build; skipping.\"\n          return 0\n"
    "          echo \"::group::[+] Starting build coccinelle...\"\n",
    "build_coccinelle function",
)

# Neutron/antman tag comes from the workflow (CLANG_NEUTRON_TAG), with a
# SIGPIPE-free glibc probe and the antman glibc compatibility patch.
antman_old = "                bash antman -S=10032024\n"
antman_new = (
    "                python3 -c \"from pathlib import Path; p=Path('antman'); s=p.read_text(); "
    "q=chr(39); old='ldd --version | head -n1 | grep -oE '+q+'[^ ]+$'+q; "
    "new='getconf GNU_LIBC_VERSION | sed '+q+'s/glibc //'+q; assert s.count(old)==2; "
    "s=s.replace(old,new); marker='msg_warn '+chr(34)+'Host glibc'; assert s.count(marker)==1; "
    "s=s.replace(marker,'msg_info '+chr(34)+'Host glibc',1); p.write_text(s)\"\n"
    "                bash antman -S=\"${CLANG_NEUTRON_TAG:-10032024}\"\n"
    "                bash antman --patch=glibc\n"
)
env = replace_once(env, antman_old, antman_new, "antman -S=10032024 call")
env = replace_once(
    env,
    '            REV="antman-10032024"\n',
    '            REV="antman-${CLANG_NEUTRON_TAG:-10032024}"\n',
    "antman cache revision",
)
path.write_text(env)

# --------------------------------------------------------------- build-process
path = WF / "build-process/action.yml"
proc = path.read_text()

# Validate and re-apply the selected kernel defaults before compiling.
kpm_marker = "          # KPM Detect\n"
hook = (
    "          # Validate the final Kconfig output before any kernel compilation.\n"
    '          bash "$CI_SCRIPTS/validate-kernel-config.sh" || exit 1\n'
    "\n"
)
proc = replace_once(proc, kpm_marker, hook + kpm_marker, "KPM Detect marker")

# Host tools use the runner linker (the toolchain's bundled GNU ld may be too
# old for the host glibc); a wrapper keeps ARM32 vDSO linking on the cross ld.
make_pat = r'(make(?: -j"\$\(nproc --all\)")?) CC="ccache clang"'
n_make = len(re.findall(make_pat, proc))
if n_make < 3:
    raise SystemExit(f"Expected at least 3 Clang make commands, found {n_make}.")
proc = re.sub(make_pat, r'\1 HOSTLD=/usr/bin/ld CC="ccache clang"', proc)

old_path = '            export PATH="$GITHUB_WORKSPACE/clang-custom/bin:$PATH"\n'
new_path = (
    '            bash "$CI_SCRIPTS/install-host-ld-wrapper.sh"\n'
    '            export PATH="$GITHUB_WORKSPACE/host-tool-bin:$GITHUB_WORKSPACE/clang-custom/bin:$PATH"\n'
)
proc = replace_once(proc, old_path, new_path, "clang-custom PATH export")
proc = re.sub(r"(actions/upload-artifact)@v4\b", r"\1@v7", proc)
path.write_text(proc)

print(
    "Framework actions adjusted: NetHunter and rootless guards, inline SUSFS compat, "
    "kernel default validation and host linker."
)
