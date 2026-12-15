from pathlib import Path

# Only the namespace hunk is expected to reject; it is completed by the inline compatibility step.
# The stat, cmdline and task_mmu hunks are ported in patches/susfs and must not reject any more.
expected_rejects = {
    "fs/namespace.c.rej": ("#include <linux/susfs_def.h>", "CL_COPY_MNT_NS BIT(25)"),
}
rejects = sorted(p for p in Path(".").rglob("*.rej"))
found = {p.as_posix() for p in rejects}
unknown = sorted(found - set(expected_rejects))
if unknown:
    raise SystemExit("::error::Unexpected rejected hunks: " + ", ".join(unknown))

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

if rejects:
    print("Validated known SUSFS rejects handled by the Samsung 4.9 compatibility step:")
    for rejected in rejects:
        print(f"  - {rejected}")
else:
    print("No rejected SUSFS hunks found.")
for rejected in rejects:
    rejected.unlink()
Path("rej_files_1.5.5.tar.gz").unlink(missing_ok=True)
