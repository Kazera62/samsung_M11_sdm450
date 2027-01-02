from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()

# The runner linker is chosen first, then flags such as -Ttext are derived from
# it. The ld.lld preference has to be applied before those flag checks, so that
# lld never receives options meant for GNU ld (lld rejects -Ttext below its
# image base).
fix = (
    "# Prefer ld.lld for the standalone runner. It implements '-z noseparate-code';\n"
    "# older GNU ld releases only print a warning and ignore the option.\n"
    "ifneq ($(shell command -v ld.lld 2>/dev/null),)\n"
    "KSU_RUNNER_LD := ld.lld\n"
    "endif\n"
    "\n"
)
done_marker = "KSU_RUNNER_LD := ld.lld\nendif\n\n"
markers = (
    "# GNU/Linaro ld defaults .text to 0x8000 on 32-bit ARM",
    "quiet_cmd_ksu_runner = CC      $@\n",
)

if done_marker in source:
    print("BakaSU preinit runner already prefers ld.lld.")
else:
    marker = next((m for m in markers if source.count(m) == 1), None)
    if marker is None:
        raise SystemExit(
            "::error::Unexpected BakaSU preinit runner Makefile layout; no change applied."
        )
    source = source.replace(marker, fix + marker, 1)
    path.write_text(source)
    print("BakaSU preinit runner now prefers ld.lld when available.")

result = path.read_text()
if "KSU_RUNNER_LD := ld.lld" not in result:
    raise SystemExit("::error::ld.lld preference was not retained in the BakaSU preinit runner Makefile.")
# Nothing that derives linker flags may run before the preference is set.
if result.index("KSU_RUNNER_LD := ld.lld") > result.index("--image-base"):
    raise SystemExit("::error::ld.lld preference must come before the linker flag checks.")
