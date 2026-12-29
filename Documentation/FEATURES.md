# Kernel features

Features of the NOCTURNE SDM450 kernel for the Samsung Galaxy M11. "Default" is the state after boot, or the default build option.

| No. | Feature | Area | Summary | Default |
|---|---|---|---|---|
| 1 | [KCAL color control](#1-kcal-color-control) | Display | Adjust display colors and picture settings | Untouched until a node is written |
| 2 | [Sound control](#2-sound-control) | Audio | Headphone, speaker and microphone gain | Codec defaults |
| 3 | [Force Fast Charge](#3-force-fast-charge) | Charging | Higher input current from USB data ports | Off |
| 4 | [TCP BBR with FQ and internal pacing](#4-tcp-bbr-with-fq-and-internal-pacing) | Network | BBR congestion control with packet pacing | On |
| 5 | [Zygote CPU-to-DDR bandwidth boost](#5-zygote-cpu-to-ddr-bandwidth-boost) | Performance | Memory bandwidth boost on app launch | On |
| 6 | [Devfreq high-priority workqueue](#6-devfreq-high-priority-workqueue) | Performance | Faster devfreq load response | On |
| 7 | [LZ4 library update](#7-lz4-library-update) | Performance | LZ4 1.9.x compression library | On |
| 8 | [Dynamic Fsync](#8-dynamic-fsync) | Storage | Deferred fsync while the screen is on | Off |
| 9 | [Link-Time Optimization (LTO)](#9-link-time-optimization-lto) | Build | ThinLTO and full LTO with Clang | Off (no LTO) |
| 10 | [Compiler optimization level](#10-compiler-optimization-level) | Build | `-O3` optimization level | `-O2` |
| 11 | [WireGuard](#11-wireguard) | Network | In-kernel WireGuard VPN | Available, no tunnel configured |
| 12 | [Boeffla wakelock blocker](#12-boeffla-wakelock-blocker) | Power | Block selected wakeup sources | Nothing blocked |
| 13 | [Adreno Idler](#13-adreno-idler) | GPU | Lower GPU frequency sooner when nearly idle | On |
| 14 | [SBalance IRQ balancer](#14-sbalance-irq-balancer) | Scheduler | Spread interrupts across CPU cores | On |
| 15 | [Zstandard 1.5.7](#15-zstandard-157) | Memory | Newer zstd for zRAM and the crypto API | Selectable |
| 16 | [Schedutil updates](#16-schedutil-updates) | CPU | Gradual IO boost and cleaner limit changes | On |
| 17 | [Polly loop optimizer](#17-polly-loop-optimizer) | Compiler | Extra loop optimization with Clang | On |
| 18 | [TCP BBRplus](#18-tcp-bbrplus) | Network | BBR variant congestion control | Available |
| 19 | [Page allocator latency](#19-page-allocator-latency) | Memory | Shorter lock and IRQ-off sections when freeing pages | On |
| 20 | [SIOPLUS I/O scheduler](#20-sioplus-io-scheduler) | Storage | Simple I/O Plus scheduler | Available |
| 21 | [GPU 650 MHz option](#21-gpu-650-mhz-option) | GPU | Optional 650 MHz Adreno 506 level | Off |
| 22 | [LZ4 1.9.4 decompressor](#22-lz4-194-decompressor) | Compression | Newer upstream LZ4 decompression code | Available |
| 23 | [ARM64 CRC32 instructions](#23-arm64-crc32-instructions) | CPU | Hardware CRC32 in the kernel library | Available |
| 24 | [ARM64 network checksum](#24-arm64-network-checksum) | Network | Optimized software checksum | Available |
| 25 | [F2FS bug fixes](#25-f2fs-bug-fixes) | Storage | F2FS fixes from f2fs-stable | Available |
| 26 | [EROFS filesystem](#26-erofs-filesystem) | Storage | Read-only EROFS with LZ4 | Available |
| 27 | [LZ4 1.9.4 compressor](#27-lz4-194-compressor) | Compression | Newer upstream LZ4 compression code | Available |
| 28 | [Sorting routines](#28-sorting-routines) | Library | Newer `sort` and `list_sort` | Available |
| 29 | [Faster process memory maps](#29-faster-process-memory-maps) | Memory | Less CPU to read `/proc/<pid>/maps` | Available |

## 1. KCAL color control

- Source: `drivers/video/fbdev/msm/mdss_mdp_kcal_ctrl.c`. Kconfig: `CONFIG_FB_MSM_MDSS_KCAL_CTRL=y`.
- Based on [savoca/kcal](https://github.com/savoca/kcal) and the Linux 4.4 variant in [PrimoDev23/kernel_xiaomi_whyred](https://github.com/PrimoDev23/kernel_xiaomi_whyred), reworked for MDP v1.7 post-processing.
- Sysfs directory: `/sys/devices/platform/kcal_ctrl.0/`.

| Node | Values | Default | Effect |
|---|---|---|---|
| `kcal` | `R G B`, each 0-256 | `256 256 256` | Channel gain; raised to `kcal_min` if lower |
| `kcal_min` | 0-256 | 35 | Lower limit for the channel gains |
| `kcal_enable` | 0 or 1 | 1 | `0` disables the blocks KCAL has configured |
| `kcal_sat` | 224-383, or 128 | 255 | Global saturation |
| `kcal_hue` | 0-1536 | 0 | Global hue |
| `kcal_val` | 128-383 | 255 | Global value |
| `kcal_cont` | 128-383 | 255 | Global contrast |

```sh
cd /sys/devices/platform/kcal_ctrl.0
echo "256 240 220" > kcal
```

### Behavior

- Nothing is programmed at boot. A color block is touched only after a related node is written, and only the picture adjustment fields that were written are enabled.
- A change takes effect with the next displayed frame. Writes made before the display pipeline is ready are applied on the next unblank.
- Settings are not saved across reboots.
- KCAL shares the PCC and picture adjustment blocks with the ROM (for example night light or display color modes). Whichever writes last wins, and `kcal_enable=0` disables the block rather than restoring the ROM setting.
- `kcal_invert` is not provided.
- Value ranges follow the upstream KCAL interface.

## 2. Sound control

- Source: `techpack/audio/asoc/codecs/sdm660_cdc/msm-digital-cdc-legacy.c`. Config: `CONFIG_SOUND_CONTROL=y` in `techpack/audio/config/sdm450auto.conf`.
- Adjusts the digital gain of the internal audio codec.
- Sysfs directory: `/sys/kernel/sound_control/`.

| Node | Values | Default | Effect |
|---|---|---|---|
| `headphone_gain` | `L R`, each -84 to 20 | codec default | Digital gain of the left and right headphone channels (RX1, RX2) |
| `mic_gain` | -10 to 20 | codec default | Digital gain of microphone decimators 1 and 2 (TX1, TX2) |
| `speaker_gain` | -10 to 20 | codec default | Digital gain of the speaker path (RX3) |

```sh
cd /sys/kernel/sound_control
echo "4 4" > headphone_gain
echo 6 > mic_gain
```

### Behavior

- Reading a node returns the current register values: two numbers for `headphone_gain`, one for the others.
- A value outside the accepted range resets that gain to `0`. Input that is not a number is rejected with `EINVAL`.
- The nodes are available once the codec has registered; before that, reads and writes return `ENODEV`.
- Settings are not saved across reboots.
- While sound control is enabled, the mixer controls `DEC1 Volume`, `DEC2 Volume`, `RX1 Digital Volume`, `RX2 Digital Volume` and `RX3 Digital Volume` are not registered, so the audio HAL does not change these gains through ALSA.

## 3. Force Fast Charge

Raises the input current limit of a standard USB data port (SDP) connection above the usual 500 mA (900 mA for USB 3) limit of the QPNP SMB5 charger. When enabled, the SDP input current limit is set to the selected level and the charger runs in high-current mode. Automatic input current limiting (AICL) still lowers the current when the source cannot supply it.

- Kconfig: `CONFIG_FORCE_FAST_CHARGE` (enabled in `nocturne_defconfig`)
- Sysfs directory: `/sys/kernel/fast_charge/`
  - `force_fast_charge`: `0` = off (default), `1` = on
  - `usb_charge_level`: input current in mA; allowed values are 500, 900, 1000, 1200 and 1500 (default 1500)
  - `fast_charge_levels`: read-only list of allowed levels
- Changes apply immediately by re-running the input current limit election.
- Settings are not saved across reboots; apply them from an init script or a kernel manager.
- Only SDP connections are affected; wall chargers and other charger types keep their normal behaviour.
- Use a cable and USB port that can deliver the selected current. A weak port can hit overcurrent protection.

## 4. TCP BBR with FQ and internal pacing

TCP BBR is the default congestion control, and the Fair Queue (FQ) packet scheduler is the default queuing discipline for network interfaces brought up after boot.

- Kconfig: `CONFIG_DEFAULT_BBR`, `CONFIG_NET_SCH_FQ` and `CONFIG_NET_SCH_FQ_DEFAULT` (all enabled in `nocturne_defconfig`).
- BBR paces its transmissions. When a flow goes through FQ, FQ does the pacing. On interfaces without FQ, TCP paces the flow itself with a high resolution timer.
- `cubic`, `reno` and `westwood` stay available through the `net.ipv4.tcp_congestion_control` sysctl.
- The default queuing discipline can be changed with the `net.core.default_qdisc` sysctl; interfaces already up keep their current one until they are brought up again.

## 5. Zygote CPU-to-DDR bandwidth boost

- Source: `drivers/devfreq/devfreq_devbw.c`, with hooks in `fs/exec.c` and `kernel/cgroup.c`. Kconfig: `CONFIG_ZYGOTE_DDR_BW_BOOST=y`.
- Raises the CPU-to-DDR bandwidth vote (the `qcom,cpubw` devfreq device) to its highest level for a short time whenever an app process forked from zygote is moved into the `top-app` cgroup. This speeds up app launches and app switching.
- The zygote process is recognised when init executes `/system/bin/app_process32` or `/system/bin/app_process64`.
- Based on the zygote top-app boost idea by Sultan Alsawaf.

### Parameters

Directory: `/sys/module/devfreq_devbw/parameters/`.

| Node | Description | Default |
|---|---|---|
| `zygote_bw_boost` | Enable the boost (`Y` or `N`) | `Y` |
| `zygote_bw_boost_ms` | Boost duration in milliseconds. `0` disables the boost | `1000` |

### Behavior

- While a boost is active, the minimum frequency of the `cpubw` devfreq device is set to its highest allowed frequency, limited by its `max_freq`. The previous minimum is restored when the duration ends.
- Repeated triggers while a boost is active extend it.
- Only the `top-app` cgroup triggers the boost, and only for processes whose parent is zygote.
- Settings are not saved across reboots.

## 6. Devfreq high-priority workqueue

- Source: `drivers/devfreq/devfreq.c`.
- The `devfreq_wq` workqueue is created with `WQ_HIGHPRI`, so devfreq monitoring work runs promptly when the CPUs are busy. This lets devfreq governors, such as the ones voting CPU-to-DDR bandwidth, react to load changes sooner.
- The workqueue keeps the freezable, unbound and memory-reclaim flags it had before.
- No sysfs nodes or parameters. Always enabled.
- The separate workqueue of the Adreno GPU governor (`governor_msm_adreno_tz`) is not changed.

## 7. LZ4 library update

The in-kernel LZ4 compressor and decompressor (`lib/lz4/`, `include/linux/lz4.h`) are updated from the legacy 2012 code to the LZ4 1.9.x based implementation used by upstream Linux 5.3 and later. This speeds up LZ4 and LZ4HC compression and decompression, which benefits ZRAM when `lz4` or `lz4hc` is selected as `comp_algorithm`.

- New API: `LZ4_compress_default()`, `LZ4_compress_HC()`, `LZ4_decompress_safe()`, `LZ4_decompress_fast()` and `LZ4_compressBound()`; the old `lz4_compress()` family is removed.
- The crypto `lz4` and `lz4hc` algorithms, pstore LZ4 compression, SquashFS LZ4 decompression and the LZ4 initramfs decompressor are ported to the new API.
- The compressed LZ4 block format is unchanged, so existing LZ4 data stays readable.

## 8. Dynamic Fsync

- Source: `fs/dyn_sync_cntrl.c`, with hooks in `fs/sync.c`. Kconfig: `CONFIG_DYNAMIC_FSYNC=y`.
- Version 2.0. Based on the dynamic fsync idea by Paul Reioux (faux123).
- While the screen is on, `fsync()` and `sync_file_range()` return immediately and writeback is left to the regular kernel flusher threads. All outstanding data is flushed when the screen turns off and on reboot or halt.
- Screen state comes from the framebuffer blank notifier of the primary display.
- `fdatasync()` and in-kernel `vfs_fsync_range()` callers are not affected.
- Sysfs directory: `/sys/kernel/dyn_fsync/`.

| Node | Access | Description |
|---|---|---|
| `Dyn_fsync_active` | read/write | `1` enables the feature, `0` disables it. Default `0` |
| `dyn_fsync_version` | read-only | Feature version |
| `dyn_fsync_suspend` | read-only | `1` while the screen is off |

### Behavior

- Writing `0` to `Dyn_fsync_active` flushes all outstanding data first, then disables the feature.
- The screen-off flush runs in a work item, so turning the screen off is not delayed.
- Data written while the screen is on and not yet written back by the kernel can be lost on a crash or sudden power loss.
- Settings are not saved across reboots.

## 9. Link-Time Optimization (LTO)

Adds a Kconfig choice for clang Link-Time Optimization. Code is optimized across file boundaries at link time.

- Kconfig choice (`Link-Time Optimization (LTO)`):
  - `CONFIG_LTO_NONE`: no LTO (default).
  - `CONFIG_LTO_CLANG_THIN`: ThinLTO. Modules are optimized in parallel from cross-module summaries.
  - `CONFIG_LTO_CLANG_FULL`: full LTO. The whole kernel is merged into one module and optimized globally.
- Both LTO modes select `CONFIG_LTO_CLANG`, `CONFIG_THIN_ARCHIVES` and `CONFIG_LD_DEAD_CODE_DATA_ELIMINATION`. ThinLTO also sets `CONFIG_THINLTO`.
- Requires clang and `llvm-ar`. When `llvm-dis` is not available, `scripts/llvm-dis-clang`, a clang-based replacement, reads symbol versions and exports from the bitcode objects.
- The LTO linker is `ld.lld`. GNU gold with the LLVMgold plug-in is used with `LTO_LINKER=gold`.
- The final `vmlinux` link uses the regular `LD`.
- `CONFIG_CFI_CLANG` requires full LTO.

## 10. Compiler optimization level

Adds a `-O3` optimization level.

- Kconfig choice (`Compiler optimization level`):
  - `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE`: `-O2` (default).
  - `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE_O3`: `-O3`.
  - `CONFIG_CC_OPTIMIZE_FOR_SIZE`: `-Os`.

## 11. WireGuard

- Source: `net/wireguard/`. Kconfig: `CONFIG_WIREGUARD=y`.
- Backport from [wireguard-linux-compat](https://github.com/WireGuard/wireguard-linux-compat) 1.0.20220627.
- Used by the kernel backend of the WireGuard app (needs root), or with `ip link add wg0 type wireguard` and the `wg` tool.
- Version: `/sys/module/wireguard/version`.

## 12. Boeffla wakelock blocker

- Source: `drivers/base/power/boeffla_wl_blocker.c`, hook in `drivers/base/power/wakeup.c`. Kconfig: `CONFIG_BOEFFLA_WL_BLOCKER=y`.
- Boeffla wakelock blocker 1.1.0 by andip71.
- Sysfs directory: `/sys/class/misc/boeffla_wakelock_blocker/`.

| Node | Values | Default | Effect |
|---|---|---|---|
| `wakelock_blocker` | Names separated by `;`, up to 1023 characters | empty | Wakeup sources to block |
| `wakelock_blocker_default` | Names separated by `;`, up to 99 characters | empty | Second block list |
| `debug` | 0 or 1 | 0 | Log blocked names; reading shows the current lists |
| `version` | read-only | 1.1.0 | Driver version |

- A name of 1 to 50 characters is matched exactly. An empty write clears a list.

## 13. Adreno Idler

- Source: `drivers/devfreq/adreno_idler.c`, hook in `drivers/devfreq/governor_msm_adreno_tz.c`. Kconfig: `CONFIG_ADRENO_IDLER=y`.
- Adreno Idler 1.1 by arter97.
- Works with the `msm-adreno-tz` GPU governor. After a run of near-idle samples it steps the frequency down one level; busy samples are left to the governor.
- Directory: `/sys/module/adreno_idler/parameters/`.

| Node | Default | Effect |
|---|---|---|
| `adreno_idler_active` | `Y` | `N` turns the idler off |
| `adreno_idler_idleworkload` | 4325 | Busy time below this counts as idle |
| `adreno_idler_idlewait` | 20 | Idle samples needed before stepping down |
| `adreno_idler_downdifferential` | 20 | Load percentage below which it may step down |

## 14. SBalance IRQ balancer

- Source: `kernel/irq/sbalance.c`. Kconfig: `CONFIG_IRQ_SBALANCE=y`.
- SBalance by Sultan Alsawaf.
- Every 3 seconds (`CONFIG_IRQ_SBALANCE_POLL_MSEC`) it counts the interrupts handled by each CPU and moves movable IRQs from the busiest core to the less busy ones. Isolated CPUs are left out.
- CPUs can be excluded at build time with `CONFIG_SBALANCE_EXCLUDE_CPUS`.
- Node: `/sys/module/sbalance/parameters/enabled`, default `Y`. `N` stops further balancing.

## 15. Zstandard 1.5.7

- Source: `lib/zstd/`, taken from Linux 6.18, with `crypto/zstd.c` moved to the new API.
- Used by the `zstd` algorithm of the crypto API, including zRAM. LZ4 stays available.
- To use it for zRAM, select it while the device is not initialized:

```sh
swapoff /dev/block/zram0
echo 1 > /sys/block/zram0/reset
echo zstd > /sys/block/zram0/comp_algorithm
echo <size> > /sys/block/zram0/disksize
mkswap /dev/block/zram0
swapon /dev/block/zram0
```

## 16. Schedutil updates

- Source: `kernel/sched/cpufreq_schedutil.c`, backported from later kernels.
- IO boost starts at the minimum frequency, doubles while IO wakeups continue and halves when they stop, instead of jumping to the maximum frequency.
- A change of the frequency limits is applied at once, without the rate limit delay, and no longer marks the current frequency as invalid.
- A frequency request held back by the rate limit or the busy CPU check is computed again on the next update.

## 17. Polly loop optimizer

- Source: `Makefile`, `init/Kconfig`. Kconfig: `CONFIG_LLVM_POLLY=y`.
- Runs LLVM Polly on loops at compile time, and also at link time when Clang LTO is enabled.
- Needs a Clang build that includes Polly, such as Neutron Clang. Other compilers build the kernel without it.

## 18. TCP BBRplus

- Source: `net/ipv4/tcp_bbrplus.c`. Kconfig: `CONFIG_TCP_CONG_BBRPLUS=y`.
- BBRplus by dog250 and cx9208, in the 4.9 port by UJX6N. It is registered as `bbrplus` beside `bbr`, and BBR stays the default.
- Each gain cycle drains the queue down to the estimated bandwidth-delay product, and the congestion window has extra room for aggregated ACKs.
- It paces packets itself when the qdisc is not `fq`.
- Select it with `sysctl -w net.ipv4.tcp_congestion_control=bbrplus` or in a kernel manager app.

## 19. Page allocator latency

- Source: `mm/page_alloc.c`. No Kconfig option; always built in.
- Backported from Linux 4.15 and 4.17 and adapted to 4.9.
- Pages leaving the per-CPU lists are picked before `zone->lock` is taken, so other CPUs wait less for the lock.
- The buddy of each page in the first batch is prefetched ahead of the merge done under the lock.
- Freeing a list of pages disables interrupts once per 32 pages instead of once per page.

## 20. SIOPLUS I/O scheduler

- Source: `block/sioplus-iosched.c`. Kconfig: `CONFIG_IOSCHED_SIOPLUS=y`.
- Simple I/O scheduler plus by Miguel Boton and Boy Petersen, adapted to 4.9. `noop` stays the default.
- Requests wait in FIFO queues with expiry times and are not sorted. Reads go first, and writes are served after being passed over several times.
- Select it with `echo sioplus > /sys/block/mmcblk0/queue/scheduler` or in a kernel manager app.

## 21. GPU 650 MHz option

Optional Adreno 506 power level of 650 MHz above the SDM450 maximum of 600 MHz.

- Kconfig: `CONFIG_M11_GPU_OC_650`, off by default. Builder input: `gpu_oc_650`.
- The 650 MHz level has its own voltage corner (8) with the CX rail at TURBO. The
  600 MHz level and every lower level keep their frequency and corner.
- Bus votes (vote / floor / ceiling): 650 MHz uses 10/10/10 and 600 MHz uses
  10/9/10. Lower levels are unchanged.
- The cold-temperature GPU voltage floor stays at 510 MHz.
- With the option off, the device tree is the same as without this feature.

Limit the maximum clock at runtime:

```
echo 600000000 > /sys/class/kgsl/kgsl-3d0/devfreq/max_freq
```

## 22. LZ4 1.9.4 decompressor

- Source: `lib/lz4/lz4_decompress.c` and `lib/lz4/lz4_upstream.h`. No new Kconfig option.
- Decompression code taken from [lz4/lz4](https://github.com/lz4/lz4) 1.9.4,
  replacing the older decompressor in the kernel. Built with `-O3`.
- Used by every LZ4 reader in the kernel, including zRAM with the `lz4` or `lz4hc`
  algorithm, SquashFS and pstore.
- The compressed format is the same. For the fast compressor see
  [section 27](#27-lz4-194-compressor).

## 23. ARM64 CRC32 instructions

- Source: `arch/arm64/lib/crc32.S`. Built when `CONFIG_CRC32=y`.
- Backported from Linux 6.12 and adapted to 4.9.
- `crc32_le`, `__crc32c_le` and `crc32_be` use the ARMv8 CRC32 instructions on
  CPUs that have them. Other CPUs use the table-based C code.
- Affects code that calls these library functions. The crypto API already had an
  ARM64 CRC32 driver (`CONFIG_CRYPTO_CRC32_ARM64`).

## 24. ARM64 network checksum

- Source: `arch/arm64/lib/csum.c`. No Kconfig option; always built in.
- Backported from Linux 6.12, replacing the generic C `do_csum` from
  `lib/checksum.c` and the generic `csum_ipv6_magic`.
- `do_csum` adds 64 bytes per loop iteration with 128-bit arithmetic. It is used
  for IP, TCP and UDP checksums that are computed in software.
- `ip_fast_csum` is unchanged.

## 25. F2FS bug fixes

- Source: `fs/f2fs/`. No new Kconfig option.
- Bug fixes from the `linux-4.9.y` branch of
  [f2fs-stable](https://github.com/jaegeuk/f2fs-stable) that were missing from
  the kernel.
- Covers data and node corruption cases, out-of-bounds reads on damaged images,
  quota, rename, swap file and error-path handling.
- The on-disk format is unchanged.

## 26. EROFS filesystem

- Source: `fs/erofs/`. Kconfig: `CONFIG_EROFS_FS=y`, with xattr, POSIX ACL,
  security labels and LZ4 compression support.
- EROFS from Linux 5.4.302, taken from the 4.9 adaptation in
  [xbill9/android_kernel_google_msm-4.9](https://github.com/xbill9/android_kernel_google_msm-4.9)
  through [RectifyData/TestKernel](https://github.com/RectifyData/TestKernel).
  Compressed data is read with the kernel's LZ4 1.9.4 decompressor.
- Read-only. Reads images with 4 KiB blocks, uncompressed or compressed with LZ4
  or LZ4HC in 4 KiB physical clusters.
- Does not read images that use newer features: big physical clusters, chunked
  files, LZMA, DEFLATE or zstd compression.

## 27. LZ4 1.9.4 compressor

- Source: `lib/lz4/lz4_compress.c` and `lib/lz4/lz4_upstream.h`. No new Kconfig option.
- Compression code taken from [lz4/lz4](https://github.com/lz4/lz4) 1.9.4, with
  the kernel's work-memory interface kept. Built with `-O3`.
- Used by zRAM with the `lz4` algorithm and by pstore.
- LZ4HC is unchanged, and the compressed format is the same.

## 28. Sorting routines

- Source: `lib/sort.c` and `lib/list_sort.c`, taken from Linux 5.4.
- `sort` uses a bottom-up heapsort, which needs fewer comparisons, and gains
  `sort_r` for comparison functions that take a private argument.
- `list_sort` uses a merge order that keeps the merges balanced and works well
  with the CPU cache. It remains stable.
- The `CONFIG_TEST_LIST_SORT` self-test is in `lib/test_list_sort.c`.

## 29. Faster process memory maps

- Source: `fs/proc/task_mmu.c` and `seq_put_hex_ll()` in `fs/seq_file.c`. No Kconfig option.
- Based on the `seq_put_hex_ll` change of Linux 4.17.
- The address, permission, offset, device and inode columns of
  `/proc/<pid>/maps` and `smaps` are written without parsing a format string.
  The text is unchanged.
