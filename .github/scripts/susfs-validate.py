from pathlib import Path
import os
import re

expected_rejects = {
    "fs/namespace.c.rej": ("#include <linux/susfs_def.h>", "CL_COPY_MNT_NS BIT(25)"),
    "fs/proc/cmdline.c.rej": ("CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG",),
    "fs/proc/task_mmu.c.rej": (
        "CONFIG_KSU_SUSFS_OPEN_REDIRECT",
        "CONFIG_KSU_SUSFS_SUS_MAP",
        "CONFIG_KSU_SUSFS_SUS_KSTAT",
    ),
    "fs/stat.c.rej": ("CONFIG_KSU_SUSFS_SUS_KSTAT",),
}
rejects = sorted(p for p in Path(".").rglob("*.rej"))
found = {p.as_posix() for p in rejects}
unknown = sorted(found - set(expected_rejects))
if unknown:
    raise SystemExit("::error::Unexpected rejected hunks: " + ", ".join(unknown))

config_path = Path("arch/arm64/configs") / os.environ["DEFCONFIG_NAME"]
config_text = config_path.read_text()
disabled_features = (
    "CONFIG_KSU_SUSFS_SUS_KSTAT",
    "CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG",
    "CONFIG_KSU_SUSFS_OPEN_REDIRECT",
    "CONFIG_KSU_SUSFS_SUS_MAP",
)
for symbol in disabled_features:
    if re.search(r"^" + re.escape(symbol) + r"=y$", config_text, re.MULTILINE):
        raise SystemExit(f"::error::{symbol} is enabled; its rejected hunks cannot be ignored.")

for rejected in rejects:
    markers = expected_rejects[rejected.as_posix()]
    rejected_text = rejected.read_text(errors="replace")
    if rejected.as_posix() == "fs/namespace.c.rej":
        if not all(marker in rejected_text for marker in markers):
            raise SystemExit(f"::error::Unexpected namespace compatibility reject: {rejected}")
        namespace = Path("fs/namespace.c").read_text()
        required = (
            "#include <linux/susfs_def.h>",
            "susfs_is_current_ksu_domain",
            "susfs_is_sdcard_android_data_not_decrypted",
            "CL_COPY_MNT_NS BIT(25)",
        )
        missing = [item for item in required if item not in namespace]
        if missing:
            raise SystemExit("::error::Samsung 4.9 namespace compatibility incomplete: " + ", ".join(missing))
    elif not any(marker in rejected_text for marker in markers):
        raise SystemExit(f"::error::Reject is not tied to a disabled optional feature: {rejected}")

if rejects:
    print("Validated known SUSFS rejects for disabled optional features / Samsung 4.9 compatibility:")
    for rejected in rejects:
        print(f"  - {rejected}")
else:
    print("No rejected SUSFS hunks found.")
for rejected in rejects:
    rejected.unlink()
Path("rej_files_1.5.5.tar.gz").unlink(missing_ok=True)
