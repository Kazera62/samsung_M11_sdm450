# Builder

CI workflow that builds the Samsung Galaxy M11 / A11 (SDM450, Linux 4.9) kernel and packs it into a flashable AnyKernel3 ZIP.

This branch contains only the build workflow and its helper scripts. The kernel source lives in the kernel branches of this repository (for example `NOCTURNE-LIMITED`), so those branches carry no CI files.

## Usage

1. Open the **Actions** tab and select **NOCTURNE SDM450 Build**.
2. Click **Run workflow** and choose `builder` as the workflow branch.
3. Fill in the inputs below and start the run.
4. Download the ZIP from the run artifacts (and from Telegram, if enabled).

## Inputs

| Input | Description | Default |
|---|---|---|
| `kernel_branch` | Kernel source branch to build | `NOCTURNE-LIMITED` |
| `kernel_name` | Kernel name; also the ZIP file name and the local version | `NOCTURNE` |
| `clang_profile` | Compiler toolchain | `Clang r416183b` |
| `root` | `Non-root`, `BakaSU + SUSFS`, or `both` | `both` |
| `enable_nethunter` | NetHunter Wi-Fi injection, HID gadget and USB Wi-Fi drivers | `false` |
| `send_zip_to_telegram` | Send the ZIP and build report to Telegram | `true` |
| `enable_performance_tuning` | Disable optional scheduler statistics and CPU frequency switch profiling | `false` |
| `cpu_default_governor` | Default CPU governor | `performance` |
| `io_default_scheduler` | Block I/O scheduler | `noop` |
| `compression_algorithm` | zRAM compressor | `lz4` |
| `tcp_default_congestion` | TCP congestion control | `bbr` |
| `config_hz` | Kernel timer tick rate | `1000` |

## Root variants

- `Non-root` builds a kernel without root.
- `BakaSU + SUSFS` builds a kernel with BakaSU and SuSFS, both fetched at their latest version.
- `both` builds the two variants in parallel and packs them into one ZIP. During installation, press Volume Up for Non-root or Volume Down for Root.

## Output

- `<kernel_name>.zip`, an AnyKernel3 package built from [Kazera62/AnyKernel3](https://github.com/Kazera62/AnyKernel3).
- A build summary with the kernel source commit, toolchain and selected options.

## Telegram (optional)

Add these repository secrets to receive the ZIP and report in a Telegram channel:

| Secret | Description |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather |
| `TELEGRAM_CHANNEL_ID` | Target channel or chat ID |

## Layout

| Path | Purpose |
|---|---|
| `.github/workflows/BUILD-NOCTURNE.yml` | The build workflow |
| `.github/scripts/` | Helper scripts used by the workflow (SuSFS and BakaSU preparation, NetHunter patches, config validation) |
