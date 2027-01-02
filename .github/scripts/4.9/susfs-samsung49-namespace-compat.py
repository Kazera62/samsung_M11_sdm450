from pathlib import Path

path = Path("fs/namespace.c")
source = path.read_text()

header_block = """#ifdef CONFIG_KSU_SUSFS
#include <linux/susfs_def.h>
#endif // #ifdef CONFIG_KSU_SUSFS
"""
header_marker = "#include <linux/fslog.h>\n"
if "#include <linux/susfs_def.h>" not in source:
    if source.count(header_marker) != 1:
        raise SystemExit("Cannot locate the Samsung fslog include for SUSFS compatibility.")
    source = source.replace(header_marker, header_block + header_marker, 1)

mount_block = """#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT
extern bool susfs_is_current_ksu_domain(void);
extern struct static_key_true susfs_is_sdcard_android_data_not_decrypted;

#define CL_COPY_MNT_NS BIT(25) /* used by copy_mnt_ns() */

#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT
"""
if "CL_COPY_MNT_NS BIT(25)" not in source:
    anchor = '#include "internal.h"\n'
    if source.count(anchor) != 1:
        raise SystemExit("Cannot locate the namespace include anchor for SUSFS compatibility.")
    source = source.replace(anchor, anchor + "\n" + mount_block, 1)

for required in (
    "#include <linux/susfs_def.h>",
    "susfs_is_current_ksu_domain",
    "susfs_is_sdcard_android_data_not_decrypted",
    "CL_COPY_MNT_NS BIT(25)",
):
    if required not in source:
        raise SystemExit(f"SUSFS compatibility adjustment missing: {required}")

path.write_text(source)
print("Applied inline Samsung Linux 4.9 SUSFS namespace compatibility.")

