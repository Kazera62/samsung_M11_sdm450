# NOCTURNE Builder

Builds the NOCTURNE kernel for Samsung Galaxy M11 / A11 (SDM450, Linux 4.9) as an AnyKernel3 ZIP.

## Usage

**Actions** → **NOCTURNE SDM450 Build** → **Run workflow** (branch `builder`).

## Options

| Input | Values | Default |
|---|---|---|
| `kernel_branch` | `NOCTURNE-LIMITED` | `NOCTURNE-LIMITED` |
| `kernel_name` | Up to 32: letters, digits, `.` `_` `-` | `NOCTURNE` |
| `root` | `Non-root`, `BakaSU + SUSFS`, `both` | `both` |
| `clang_profile` | Neutron 24, Neutron 19, AOSP r522817, ZyC 14 | Neutron 24 |
| `lto_mode` | `none`, `thin`, `full` | `none` |
| `cc_optimization` | `O2`, `O3` | `O2` |
| `cpu_default_governor` | `schedutil`, `performance`, `ondemand`, `powersave` | `schedutil` |
| `io_default_scheduler` | `deadline`, `noop`, `cfq`, `sioplus` | `deadline` |
| `compression_algorithm` | `lz4`, `lz4hc`, `lzo`, `zstd` | `lz4` |
| `tcp_default_congestion` | `bbr`, `bbrplus`, `cubic`, `westwood`, `reno` | `bbr` |
| `config_hz` | `100`, `250`, `300`, `1000` | `300` |
| `gpu_oc_650` | GPU 650 MHz | off |
| `enable_nethunter` | NetHunter Wi-Fi and HID | off |
| `send_zip_to_telegram` | Send ZIP and report | on |

## Output

`<kernel_name>-M11-A11.zip`, in the run artifacts for 1 day.

With `both`, choose at install: **Volume Up** = Non-root, **Volume Down** = Root.

## Linux 4.19

**Actions** → **NOCTURNE 4.19 SDM450 Build** → **Run workflow** (branch `builder`). Source: `NOCTURNE-LIMITED-4.19`, output `<kernel_name>-4.19-M11-A11.zip`.

| Input | Values | Default |
|---|---|---|
| `kernel_name` | Up to 32: letters, digits, `.` `_` `-` | `NOCTURNE` |
| `clang_tag` | Neutron `05012024`, `10032024` | `05012024` |
| `lto_mode` | `none`, `thin`, `full` | `none` |
| `cpu_default_governor` | `schedutil`, `performance`, `powersave` | `schedutil` |
| `compression_algorithm` | `lz4`, `lzo`, `zstd` | `lz4` |
| `tcp_default_congestion` | `bbr`, `cubic`, `westwood`, `reno` | `bbr` |
| `config_hz` | `100`, `250`, `300`, `1000` | `300` |
| `send_zip_to_telegram` | Send ZIP | on |

## Telegram

Optional secrets: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHANNEL_ID`.
