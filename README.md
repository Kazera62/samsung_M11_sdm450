# NOCTURNE SDM450

Linux 4.9 kernel for Samsung Galaxy M11 (`m11q`, Qualcomm SDM450).

## Features

### Performance
- [LTO](Documentation/FEATURES.md#9-link-time-optimization-lto), [`-O3`](Documentation/FEATURES.md#10-compiler-optimization-level) and [Polly](Documentation/FEATURES.md#17-polly-loop-optimizer)
- [Schedutil updates](Documentation/FEATURES.md#16-schedutil-updates) and [SBalance IRQ balancer](Documentation/FEATURES.md#14-sbalance-irq-balancer)
- [Zygote bandwidth boost](Documentation/FEATURES.md#5-zygote-cpu-to-ddr-bandwidth-boost) and [devfreq workqueue](Documentation/FEATURES.md#6-devfreq-high-priority-workqueue)
- [ARM64 CRC32](Documentation/FEATURES.md#23-arm64-crc32-instructions) and [sorting routines](Documentation/FEATURES.md#28-sorting-routines)

### Memory and compression
- [LZ4 1.9.4](Documentation/FEATURES.md#7-lz4-library-update): [compressor](Documentation/FEATURES.md#27-lz4-194-compressor) and [decompressor](Documentation/FEATURES.md#22-lz4-194-decompressor)
- [Zstandard 1.5.7](Documentation/FEATURES.md#15-zstandard-157)
- [Page allocator latency](Documentation/FEATURES.md#19-page-allocator-latency) and [faster memory maps](Documentation/FEATURES.md#29-faster-process-memory-maps)

### Storage
- [F2FS fixes](Documentation/FEATURES.md#25-f2fs-bug-fixes) and [EROFS](Documentation/FEATURES.md#26-erofs-filesystem)
- [SIOPLUS I/O scheduler](Documentation/FEATURES.md#20-sioplus-io-scheduler)
- [Dynamic Fsync](Documentation/FEATURES.md#8-dynamic-fsync)

### Network
- [TCP BBR](Documentation/FEATURES.md#4-tcp-bbr-with-fq-and-internal-pacing) and [BBRplus](Documentation/FEATURES.md#18-tcp-bbrplus)
- [WireGuard](Documentation/FEATURES.md#11-wireguard)
- [ARM64 network checksum](Documentation/FEATURES.md#24-arm64-network-checksum)

### Display, audio and graphics
- [KCAL color control](Documentation/FEATURES.md#1-kcal-color-control)
- [Sound control](Documentation/FEATURES.md#2-sound-control)
- [Adreno Idler](Documentation/FEATURES.md#13-adreno-idler) and [optional GPU 650 MHz](Documentation/FEATURES.md#21-gpu-650-mhz-option)

### Battery and charging
- [Force Fast Charge](Documentation/FEATURES.md#3-force-fast-charge)
- [Boeffla wakelock blocker](Documentation/FEATURES.md#12-boeffla-wakelock-blocker)

## Documentation

- [Features](Documentation/FEATURES.md): settings, sysfs nodes and behavior of each feature
