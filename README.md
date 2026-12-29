# NOCTURNE SDM450

Linux 4.9 kernel for Samsung Galaxy M11 (`m11q`, Qualcomm SDM450).

## Features

1. [KCAL color control](Documentation/FEATURES.md#1-kcal-color-control): Adjust display colors and picture settings
2. [Sound control](Documentation/FEATURES.md#2-sound-control): Headphone, speaker and microphone gain
3. [Force Fast Charge](Documentation/FEATURES.md#3-force-fast-charge): Higher input current from USB data ports
4. [TCP BBR with FQ and internal pacing](Documentation/FEATURES.md#4-tcp-bbr-with-fq-and-internal-pacing): BBR congestion control with packet pacing
5. [Zygote CPU-to-DDR bandwidth boost](Documentation/FEATURES.md#5-zygote-cpu-to-ddr-bandwidth-boost): Memory bandwidth boost on app launch
6. [Devfreq high-priority workqueue](Documentation/FEATURES.md#6-devfreq-high-priority-workqueue): Faster devfreq load response
7. [LZ4 library update](Documentation/FEATURES.md#7-lz4-library-update): LZ4 1.9.x compression library
8. [Dynamic Fsync](Documentation/FEATURES.md#8-dynamic-fsync): Deferred fsync while the screen is on
9. [Link-Time Optimization (LTO)](Documentation/FEATURES.md#9-link-time-optimization-lto): ThinLTO and full LTO with Clang
10. [Compiler optimization level](Documentation/FEATURES.md#10-compiler-optimization-level): `-O3` optimization level
11. [WireGuard](Documentation/FEATURES.md#11-wireguard): In-kernel WireGuard VPN
12. [Boeffla wakelock blocker](Documentation/FEATURES.md#12-boeffla-wakelock-blocker): Block selected wakeup sources
13. [Adreno Idler](Documentation/FEATURES.md#13-adreno-idler): Lower GPU frequency sooner when nearly idle
14. [SBalance IRQ balancer](Documentation/FEATURES.md#14-sbalance-irq-balancer): Spread interrupts across CPU cores
15. [Zstandard 1.5.7](Documentation/FEATURES.md#15-zstandard-157): Newer zstd for zRAM and the crypto API
16. [Schedutil updates](Documentation/FEATURES.md#16-schedutil-updates): Gradual IO boost and cleaner limit changes
17. [Polly loop optimizer](Documentation/FEATURES.md#17-polly-loop-optimizer): Extra loop optimization with Clang
18. [TCP BBRplus](Documentation/FEATURES.md#18-tcp-bbrplus): BBR variant, selectable as `bbrplus`
19. [Page allocator latency](Documentation/FEATURES.md#19-page-allocator-latency): shorter lock and IRQ-off sections when freeing pages
20. [SIOPLUS I/O scheduler](Documentation/FEATURES.md#20-sioplus-io-scheduler): low-overhead scheduler, selectable as `sioplus`
21. [GPU 650 MHz option](Documentation/FEATURES.md#21-gpu-650-mhz-option): optional 650 MHz Adreno 506 level
22. [LZ4 1.9.4 decompressor](Documentation/FEATURES.md#22-lz4-194-decompressor): newer upstream LZ4 decompression code
23. [ARM64 CRC32 instructions](Documentation/FEATURES.md#23-arm64-crc32-instructions): hardware CRC32 for the kernel library
24. [ARM64 network checksum](Documentation/FEATURES.md#24-arm64-network-checksum): faster software checksum for network packets
25. [F2FS bug fixes](Documentation/FEATURES.md#25-f2fs-bug-fixes): missing fixes from f2fs-stable
26. [EROFS filesystem](Documentation/FEATURES.md#26-erofs-filesystem): read-only filesystem used by some ROM images
27. [LZ4 1.9.4 compressor](Documentation/FEATURES.md#27-lz4-194-compressor): newer upstream LZ4 compression code
28. [Sorting routines](Documentation/FEATURES.md#28-sorting-routines): newer `sort` and `list_sort`
29. [Faster process memory maps](Documentation/FEATURES.md#29-faster-process-memory-maps): less CPU to read `/proc/<pid>/maps`

## Documentation

- [Features](Documentation/FEATURES.md): settings, sysfs nodes and behavior of each feature
