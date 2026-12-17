from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
marker = "quiet_cmd_ksu_runner = CC      $@\n"
fix = (
    "# Prefer ld.lld for the standalone runner. It implements '-z noseparate-code';\n"
    "# older GNU ld releases only print a warning and ignore the option.\n"
    "ifneq ($(shell command -v ld.lld 2>/dev/null),)\n"
    "KSU_RUNNER_LD := ld.lld\n"
    "endif\n"
    "\n"
)
if "KSU_RUNNER_LD := ld.lld\nendif\n\nquiet_cmd_ksu_runner" in source:
    print("BakaSU preinit runner already prefers ld.lld.")
else:
    if source.count(marker) != 1:
        raise SystemExit(
            "::error::Unexpected BakaSU preinit runner Makefile layout; no change applied."
        )
    source = source.replace(marker, fix + marker, 1)
    path.write_text(source)
    print("BakaSU preinit runner now prefers ld.lld when available.")
if "KSU_RUNNER_LD := ld.lld" not in path.read_text():
    raise SystemExit("::error::ld.lld preference was not retained in the BakaSU preinit runner Makefile.")
