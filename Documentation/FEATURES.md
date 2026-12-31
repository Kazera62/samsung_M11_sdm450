# Kernel features

NOCTURNE SDM450 for the Samsung Galaxy M11. Defaults are the state after boot, or the default build option. Runtime settings are not saved across reboots.

## Performance

### LTO, -O3 and Polly

| Option | Default | Effect |
|---|---|---|
| `CONFIG_LTO_NONE` | yes | No LTO |
| `CONFIG_LTO_CLANG_THIN` | | ThinLTO, modules optimized in parallel |
| `CONFIG_LTO_CLANG_FULL` | | Full LTO, whole kernel optimized as one module |
| `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE` | yes | `-O2` |
| `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE_O3` | | `-O3` |
| `CONFIG_CC_OPTIMIZE_FOR_SIZE` | | `-Os` |
| `CONFIG_LLVM_POLLY` | on | Polly loop optimizer, also at link time with LTO |

- LTO modes select `CONFIG_LTO_CLANG`, `CONFIG_THIN_ARCHIVES` and `CONFIG_LD_DEAD_CODE_DATA_ELIMINATION`. ThinLTO also sets `CONFIG_THINLTO`.
- LTO needs clang and `llvm-ar`, and links with `ld.lld` (GNU gold with LLVMgold: `LTO_LINKER=gold`). The final `vmlinux` link uses `LD`.
- Without `llvm-dis`, `scripts/llvm-dis-clang` reads symbol versions and exports from bitcode.
- `CONFIG_CFI_CLANG` requires full LTO.
- Polly needs a Clang that includes it, such as Neutron Clang. Other compilers build without it.

### Schedutil updates

Source: `kernel/sched/cpufreq_schedutil.c`.

- Frequency limit changes apply at once, without the rate limit delay, and keep the current frequency valid.
- A request held back by the rate limit or busy CPU check is computed again on the next update.

### SBalance IRQ balancer

Source: `kernel/irq/sbalance.c` (`CONFIG_IRQ_SBALANCE=y`), by Sultan Alsawaf.

- Every 3 seconds (`CONFIG_IRQ_SBALANCE_POLL_MSEC`), moves movable IRQs from the busiest core to less busy ones. Isolated CPUs are skipped.
- Exclude CPUs at build time with `CONFIG_SBALANCE_EXCLUDE_CPUS`.
- `/sys/module/sbalance/parameters/enabled`: default `Y`, `N` stops balancing.

### Zygote bandwidth boost

Source: `drivers/devfreq/devfreq_devbw.c`, hooks in `fs/exec.c` and `kernel/cgroup.c` (`CONFIG_ZYGOTE_DDR_BW_BOOST=y`). Idea by Sultan Alsawaf.

Speeds up app launches and switching: when a zygote child enters the `top-app` cgroup, the CPU-to-DDR bandwidth (`qcom,cpubw`) is held at its highest allowed level (`max_freq`), then restored. New triggers extend the boost. Zygote is recognised when init runs `/system/bin/app_process32` or `/system/bin/app_process64`.

Directory: `/sys/module/devfreq_devbw/parameters/`

| Node | Default | Effect |
|---|---|---|
| `zygote_bw_boost` | `Y` | `Y` or `N` |
| `zygote_bw_boost_ms` | `1000` | Duration in ms, `0` disables |

### Devfreq high-priority workqueue

Source: `drivers/devfreq/devfreq.c`. Always on.

- `devfreq_wq` uses `WQ_HIGHPRI`, so governors react to load sooner under busy CPUs.
- The Adreno GPU governor (`governor_msm_adreno_tz`) keeps its own workqueue.

### ARM64 CRC32

Source: `arch/arm64/lib/crc32.S` (`CONFIG_CRC32=y`), from Linux 6.12.

- `crc32_le`, `__crc32c_le` and `crc32_be` use ARMv8 CRC32 instructions where available, C tables otherwise.
- The crypto API has its own driver (`CONFIG_CRYPTO_CRC32_ARM64`).

### Sorting routines

Source: `lib/sort.c` and `lib/list_sort.c`, from Linux 5.4.

- `sort` uses bottom-up heapsort with fewer comparisons, and adds `sort_r` for a private argument.
- `list_sort` is stable, with balanced, cache-friendly merges.
- Self-test: `lib/test_list_sort.c` (`CONFIG_TEST_LIST_SORT`).

### Quieter kernel log

Frequent input booster, FocalTech touch and charger property messages are debug messages, so they no longer fill the kernel log.

### Less debug overhead

IPC logging (`CONFIG_IPC_LOGGING`) and CoreSight hardware tracing (`CONFIG_CORESIGHT`) are disabled.

## Memory and compression

### LZ4 1.9.4

Source: `lib/lz4/`, `include/linux/lz4.h`. Compressor and decompressor from [lz4/lz4](https://github.com/lz4/lz4) 1.9.4, built with `-O3`.

- Used by zRAM (`lz4`, `lz4hc`), SquashFS, pstore, initramfs and EROFS.
- API: `LZ4_compress_default()`, `LZ4_compress_HC()`, `LZ4_decompress_safe()`, `LZ4_decompress_fast()`, `LZ4_compressBound()`. The old `lz4_compress()` family is removed.
- LZ4HC compression uses the Linux 5.3 LZ4 1.9.x code.
- The block format is unchanged, so existing data stays readable.

### Zstandard 1.5.7

Source: `lib/zstd/` from Linux 6.18, with `crypto/zstd.c` on the new API. Used by `zstd` in the crypto API, including zRAM.

Select it for zRAM:

```sh
swapoff /dev/block/zram0
echo 1 > /sys/block/zram0/reset
echo zstd > /sys/block/zram0/comp_algorithm
echo <size> > /sys/block/zram0/disksize
mkswap /dev/block/zram0
swapon /dev/block/zram0
```

### Page allocator latency

Source: `mm/page_alloc.c`, from Linux 4.15 and 4.17. Always on.

- Pages leaving per-CPU lists are picked before taking `zone->lock`, and their buddies are prefetched.
- Freeing a page list disables interrupts once per 32 pages instead of once per page.

### Faster memory maps

Source: `fs/proc/task_mmu.c`, `seq_put_hex_ll()` in `fs/seq_file.c`. Based on Linux 4.17.

`/proc/<pid>/maps` and `smaps` are written without parsing format strings. The text is unchanged.

## Storage

### 512 KB read-ahead

Block devices start with a read-ahead of 512 KB instead of 128 KB. Change it per device:

```sh
echo 128 > /sys/block/mmcblk0/queue/read_ahead_kb
```

### F2FS fixes

Source: `fs/f2fs/`. Fixes from the `linux-4.9.y` branch of [f2fs-stable](https://github.com/jaegeuk/f2fs-stable).

Covers data and node corruption, out-of-bounds reads on damaged images, quota, rename, swap files and error paths. The on-disk format is unchanged.

### EROFS

Source: `fs/erofs/` (`CONFIG_EROFS_FS=y`, with xattr, POSIX ACL, security labels and LZ4). From Linux 5.4.302, using the 4.9 adaptation in [xbill9/android_kernel_google_msm-4.9](https://github.com/xbill9/android_kernel_google_msm-4.9) via [RectifyData/TestKernel](https://github.com/RectifyData/TestKernel).

- Read-only. 4 KiB blocks, uncompressed or LZ4/LZ4HC in 4 KiB physical clusters.
- Not supported: big physical clusters, chunked files, LZMA, DEFLATE, zstd.

### SIOPLUS I/O scheduler

Source: `block/sioplus-iosched.c` (`CONFIG_IOSCHED_SIOPLUS=y`), by Miguel Boton and Boy Petersen.

- Unsorted FIFO queues with expiry times. Reads go first; writes are served after being passed over several times.
- `noop` stays the default. Select: `echo sioplus > /sys/block/mmcblk0/queue/scheduler`

### Dynamic Fsync

Source: `fs/dyn_sync_cntrl.c`, hooks in `fs/sync.c` (`CONFIG_DYNAMIC_FSYNC=y`). Version 2.0, idea by Paul Reioux (faux123). Default off.

While the screen is on, `fsync()` and `sync_file_range()` return immediately. Data is flushed by the kernel flusher threads, at screen off, and on reboot or halt. `fdatasync()` and in-kernel `vfs_fsync_range()` are not affected.

**Data not yet written back can be lost on a crash or power loss.**

Directory: `/sys/kernel/dyn_fsync/`

| Node | Access | Effect |
|---|---|---|
| `Dyn_fsync_active` | read/write | `1` on, `0` off (flushes first). Default `0` |
| `dyn_fsync_version` | read-only | Version |
| `dyn_fsync_suspend` | read-only | `1` while the screen is off |

## Network

### TCP BBR and BBRplus

`CONFIG_DEFAULT_BBR`, `CONFIG_NET_SCH_FQ`, `CONFIG_NET_SCH_FQ_DEFAULT` and `CONFIG_TCP_CONG_BBRPLUS` are enabled.

- BBR is the default congestion control, FQ the default qdisc. Without FQ, TCP paces itself.
- `bbrplus` (`net/ipv4/tcp_bbrplus.c`, by dog250 and cx9208, 4.9 port by UJX6N) drains the queue each gain cycle and allows extra window for aggregated ACKs.
- `cubic`, `reno` and `westwood` are also available.
- Select: `sysctl -w net.ipv4.tcp_congestion_control=bbrplus`
- `net.core.default_qdisc` changes the qdisc for interfaces brought up afterwards.

### WireGuard

Source: `net/wireguard/` (`CONFIG_WIREGUARD=y`), from [wireguard-linux-compat](https://github.com/WireGuard/wireguard-linux-compat) 1.0.20220627.

- Use the WireGuard app's kernel backend (root), or `ip link add wg0 type wireguard` with `wg`.
- Version: `/sys/module/wireguard/version`

### ARM64 network checksum

Source: `arch/arm64/lib/csum.c`, from Linux 6.12. Always on.

Optimized `do_csum` (64 bytes per loop) and `csum_ipv6_magic` for software IP, TCP and UDP checksums. `ip_fast_csum` is unchanged.

## Display, audio and graphics

### KCAL color control

Source: `drivers/video/fbdev/msm/mdss_mdp_kcal_ctrl.c` (`CONFIG_FB_MSM_MDSS_KCAL_CTRL=y`). Based on [savoca/kcal](https://github.com/savoca/kcal) and [PrimoDev23/kernel_xiaomi_whyred](https://github.com/PrimoDev23/kernel_xiaomi_whyred), reworked for MDP v1.7.

Directory: `/sys/devices/platform/kcal_ctrl.0/`

| Node | Values | Default | Effect |
|---|---|---|---|
| `kcal` | `R G B`, each 0-256 | `256 256 256` | Channel gain, raised to `kcal_min` if lower |
| `kcal_min` | 0-256 | 35 | Lowest channel gain |
| `kcal_enable` | 0 or 1 | 1 | `0` disables the blocks KCAL configured |
| `kcal_sat` | 224-383, or 128 | 255 | Saturation |
| `kcal_hue` | 0-1536 | 0 | Hue |
| `kcal_val` | 128-383 | 255 | Value |
| `kcal_cont` | 128-383 | 255 | Contrast |

```sh
echo "256 240 220" > /sys/devices/platform/kcal_ctrl.0/kcal
```

- Nothing is programmed until a node is written. Changes show on the next frame, or the next unblank if the display is not ready.
- Color blocks are shared with the ROM (night light, color modes): the last write wins. `kcal_enable=0` disables the block and does not restore the ROM setting.
- `kcal_invert` is not provided.

### Sound control

Source: `techpack/audio/asoc/codecs/sdm660_cdc/msm-digital-cdc-legacy.c`. `CONFIG_SOUND_CONTROL=y` in `techpack/audio/config/sdm450auto.conf`.

Directory: `/sys/kernel/sound_control/`. Defaults are the codec defaults.

| Node | Values | Digital gain of |
|---|---|---|
| `headphone_gain` | `L R`, each -84 to 20 | Headphone channels (RX1, RX2) |
| `mic_gain` | -10 to 20 | Microphone decimators (TX1, TX2) |
| `speaker_gain` | -10 to 20 | Speaker (RX3) |

```sh
echo "4 4" > /sys/kernel/sound_control/headphone_gain
```

- Out-of-range values reset that gain to `0`; non-numbers return `EINVAL`.
- Before the codec registers, access returns `ENODEV`.
- The ALSA controls `DEC1 Volume`, `DEC2 Volume`, `RX1 Digital Volume`, `RX2 Digital Volume` and `RX3 Digital Volume` are not registered, so the audio HAL cannot change these gains.

### Adreno Idler

Source: `drivers/devfreq/adreno_idler.c` (`CONFIG_ADRENO_IDLER=y`), version 1.1 by arter97.

Off by default. When on, with the `msm-adreno-tz` governor, it steps the GPU frequency down one level after a run of near-idle samples.

Directory: `/sys/module/adreno_idler/parameters/`

| Node | Default | Effect |
|---|---|---|
| `adreno_idler_active` | `N` | `Y` turns it on |
| `adreno_idler_idleworkload` | 4325 | Busy time below this is idle |
| `adreno_idler_idlewait` | 20 | Idle samples before stepping down |
| `adreno_idler_downdifferential` | 20 | Load percentage below which it may step down |

### GPU 650 MHz option

Optional Adreno 506 level above the stock 600 MHz. `CONFIG_M11_GPU_OC_650`, default off; builder input `gpu_oc_650`.

- 650 MHz uses voltage corner 8 (CX rail at TURBO) and bus vote 10/10/10; 600 MHz uses 10/9/10 (vote/floor/ceiling).
- Lower levels and the 510 MHz cold-temperature voltage floor are unchanged.
- With the option off, the device tree is unchanged.

Limit the maximum clock:

```sh
echo 600000000 > /sys/class/kgsl/kgsl-3d0/devfreq/max_freq
```

## Battery and charging

### Force Fast Charge

`CONFIG_FORCE_FAST_CHARGE=y`. Raises the input current of USB data ports (SDP) above 500 mA (900 mA on USB 3). Wall chargers are not affected.

Directory: `/sys/kernel/fast_charge/`

| Node | Values | Default |
|---|---|---|
| `force_fast_charge` | `0` off, `1` on | `0` |
| `usb_charge_level` | 500, 900, 1000, 1200, 1500 (mA) | 1500 |
| `fast_charge_levels` | read-only list of levels | |

- Changes apply immediately. AICL still lowers the current if the source cannot supply it.
- Use a cable and port that can deliver the selected current. A weak port can hit overcurrent protection.

### Boeffla wakelock blocker

Source: `drivers/base/power/boeffla_wl_blocker.c`, hook in `drivers/base/power/wakeup.c` (`CONFIG_BOEFFLA_WL_BLOCKER=y`), version 1.1.0 by andip71.

Directory: `/sys/class/misc/boeffla_wakelock_blocker/`

| Node | Default | Effect |
|---|---|---|
| `wakelock_blocker` | empty | Names to block, `;` separated, up to 1023 characters |
| `wakelock_blocker_default` | empty | Second list, up to 99 characters |
| `debug` | 0 | `1` logs blocked names; reading shows the lists |
| `version` | 1.1.0 | Read-only |

Names (1 to 50 characters) match exactly. An empty write clears a list.
