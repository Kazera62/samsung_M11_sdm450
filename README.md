# NOCTURNE SDM450

Linux 4.9 kernel for Samsung Galaxy M11 (`m11q`, Qualcomm SDM450).

## Features

### Performance
- [LTO, `-O3` and Polly](Documentation/FEATURES.md#lto--o3-and-polly)
- [Schedutil updates](Documentation/FEATURES.md#schedutil-updates) and [SBalance IRQ balancer](Documentation/FEATURES.md#sbalance-irq-balancer)
- [Zygote bandwidth boost](Documentation/FEATURES.md#zygote-bandwidth-boost) and [devfreq workqueue](Documentation/FEATURES.md#devfreq-high-priority-workqueue)
- [ARM64 CRC32](Documentation/FEATURES.md#arm64-crc32) and [sorting routines](Documentation/FEATURES.md#sorting-routines)

### Memory and compression
- [LZ4 1.9.4](Documentation/FEATURES.md#lz4-194)
- [Zstandard 1.5.7](Documentation/FEATURES.md#zstandard-157)
- [Page allocator latency](Documentation/FEATURES.md#page-allocator-latency) and [faster memory maps](Documentation/FEATURES.md#faster-memory-maps)

### Storage
- [F2FS fixes](Documentation/FEATURES.md#f2fs-fixes) and [EROFS](Documentation/FEATURES.md#erofs)
- [SIOPLUS I/O scheduler](Documentation/FEATURES.md#sioplus-io-scheduler)
- [Dynamic Fsync](Documentation/FEATURES.md#dynamic-fsync)

### Network
- [TCP BBR and BBRplus](Documentation/FEATURES.md#tcp-bbr-and-bbrplus)
- [WireGuard](Documentation/FEATURES.md#wireguard)
- [ARM64 network checksum](Documentation/FEATURES.md#arm64-network-checksum)

### Display, audio and graphics
- [KCAL color control](Documentation/FEATURES.md#kcal-color-control)
- [Sound control](Documentation/FEATURES.md#sound-control)
- [Adreno Idler](Documentation/FEATURES.md#adreno-idler) and [optional GPU 650 MHz](Documentation/FEATURES.md#gpu-650-mhz-option)

### Battery and charging
- [Force Fast Charge](Documentation/FEATURES.md#force-fast-charge)
- [Boeffla wakelock blocker](Documentation/FEATURES.md#boeffla-wakelock-blocker)

## Documentation

- [Features](Documentation/FEATURES.md): settings, sysfs nodes and behavior of each feature
