# Kernel features

## Link-Time Optimization (LTO)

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

## Compiler optimization level and Cortex-A53 tuning

Adds a `-O3` optimization level and a Cortex-A53 code generation option.

- Kconfig choice (`Compiler optimization level`):
  - `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE`: `-O2` (default).
  - `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE_O3`: `-O3`.
  - `CONFIG_CC_OPTIMIZE_FOR_SIZE`: `-Os`.
- `CONFIG_ARM64_CORTEX_A53_TUNE` passes `-mtune=cortex-a53` so instruction scheduling targets the Cortex-A53 cores. The generated code still runs on any ARMv8-A CPU. It is disabled by default.

## TCP BBR with FQ and internal pacing

TCP BBR is the default congestion control, and the Fair Queue (FQ) packet scheduler is the default queuing discipline for network interfaces brought up after boot.

- Kconfig: `CONFIG_DEFAULT_BBR`, `CONFIG_NET_SCH_FQ` and `CONFIG_NET_SCH_FQ_DEFAULT` (all enabled in `nocturne_defconfig`).
- BBR paces its transmissions. When a flow goes through FQ, FQ does the pacing. On interfaces without FQ, TCP paces the flow itself with a high resolution timer.
- `cubic`, `reno` and `westwood` stay available through the `net.ipv4.tcp_congestion_control` sysctl.
- The default queuing discipline can be changed with the `net.core.default_qdisc` sysctl; interfaces already up keep their current one until they are brought up again.
