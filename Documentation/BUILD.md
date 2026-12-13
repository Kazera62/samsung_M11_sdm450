# Build

How to build the NOCTURNE kernel (`NOCTURNE-LIMITED` branch) with GitHub Actions.

## Starting a build

1. Open the **Actions** tab of the repository.
2. Select the **BUILD-NOCTURNE** workflow.
3. Click **Run workflow**, choose the branch, fill in the inputs and run it.

The result is an AnyKernel3 ZIP uploaded as an artifact (and sent to Telegram if enabled).

## Inputs

### Basics

| Input | Default | Options |
|---|---|---|
| `kernel_name` | `NOCTURNE` | free text |
| `clang_profile` | `Clang r416183b` | Clang r416183b, Neutron Clang 24.0.0git, Neutron Clang 19.0.0git, Neutron Clang 14.0.0, ZyC Clang 14.0.6, ZyC Clang 12.0.1, Proton Clang |
| `send_zip_to_telegram` | `true` | true / false |

### Root

| Input | Default | Options |
|---|---|---|
| `root` | `both` | Non-root, BakaSU + SUSFS, both |
| `enable_nethunter` | `false` | true / false |

BakaSU and SUSFS are always fetched at their latest version.

With `both`, the Non-root and the BakaSU + SUSFS kernels are built as two parallel jobs and put into one ZIP. The installer asks which kernel to flash: **Volume Up** installs Non-root, **Volume Down** installs BakaSU + SUSFS. The installer waits until a volume key is pressed. A ZIP with a single variant installs it without asking.

### Kernel defaults

| Input | Default | Options |
|---|---|---|
| `cpu_default_governor` | `performance` | performance, schedutil, ondemand, conservative, userspace, powersave |
| `io_default_scheduler` | `noop` | noop, deadline, cfq |
| `compression_algorithm` | `lz4` | lz4, lzo, zstd, lz4hc |
| `tcp_default_congestion` | `bbr` | bbr, cubic, westwood, htcp, hybla, veno, vegas, cdg, dctcp, bic, reno |
| `config_hz` | `1000` | 100, 250, 300, 1000 |
| `enable_performance_tuning` | `false` | true / false |

`enable_performance_tuning` disables optional scheduler statistics and CPU frequency switch profiling to reduce instrumentation overhead.

## What a run does

1. Validates the inputs.
2. Fetches the build framework (`JackA1ltman/NonGKI_Kernel_Build_2nd`, `mainline`) and the helper scripts from the selected branch.
3. Adapts the framework with `tune-upstream-actions.py`.
4. Fetches the Clang toolchain, the kernel source and AnyKernel3 (`Kazera62/AnyKernel3`).
5. If root is selected: applies BakaSU, the syscall hook and SUSFS, including the rejected-hunks patch (`patches/susfs/samsung-4.9-rejected-hunks.patch`), then validates them.
6. Applies the selected kernel defaults.
7. Compiles with `a11q_open_defconfig`.
8. Verifies governor, timer tick, NetHunter, and the Image and DTB output.
9. Packages one ZIP per variant, then uploads its `Image.gz-dtb` for the packaging job.
10. The packaging job puts `Image.gz-dtb.nonroot` and/or `Image.gz-dtb.root` into one AnyKernel3 ZIP named `<kernel_name>.zip` (only `META-INF`, `tools`, `anykernel.sh`, `LICENSE`, `README.md`, `dtb` when present, and the images), validates it, uploads it as an artifact and sends it to Telegram.

## Toolchains

| Profile | Source |
|---|---|
| Clang r416183b | LineageOS clang-r416183b |
| Proton Clang | kdrag0n/proton-clang |
| ZyC Clang 14.0.6 / 12.0.1 | ZyC releases |
| Neutron Clang 14.0.0 | tw3akslow/neutron-toolchain (Neutron-14) |
| Neutron Clang 19.0.0git / 24.0.0git | antman |

Neutron 19 and 24 use the integrated assembler (`LLVM_IAS=1`); the other toolchains use the GNU assembler.

## Helper scripts

The scripts live in `.github/scripts` and are fetched from the branch selected for the run. There is one script per pipeline step (input validation, SUSFS, kernel defaults, Image/DTB validation, package validation, metadata).
