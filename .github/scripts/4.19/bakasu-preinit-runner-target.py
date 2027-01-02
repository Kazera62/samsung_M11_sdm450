from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
marker = "\t-ffunction-sections -fdata-sections\n"
fix = (
    "\n# This kernel is ARM64, but legacy build wrappers may leave the standalone\n"
    "# preinit runner without CLANG_FLAGS' target triple. Force its ELF machine\n"
    "# type to AArch64 before the cross-linker embeds it in the kernel.\n"
    "ifeq ($(ARCH),arm64)\n"
    "KSU_RUNNER_CFLAGS += --target=aarch64-linux-gnu\n"
    "endif\n"
)
if "KSU_RUNNER_CFLAGS += --target=aarch64-linux-gnu" in source:
    print("BakaSU preinit runner already has explicit ARM64 target flag.")
else:
    if source.count(marker) != 1:
        raise SystemExit(
            "::error::Unexpected BakaSU preinit runner Makefile layout; no change applied."
        )
    source = source.replace(marker, marker + fix, 1)
    path.write_text(source)
    print("Added explicit AArch64 target to BakaSU preinit runner compilation.")
if "KSU_RUNNER_CFLAGS += --target=aarch64-linux-gnu" not in source:
    raise SystemExit("::error::AArch64 target flag was not retained in the BakaSU preinit runner Makefile.")
