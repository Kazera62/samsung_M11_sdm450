"""Place the SUSFS hunks that the stock 4.19 patch cannot place on this tree.

Run from the kernel source root, after the patch. Every reject and every anchor
must match exactly, so an upstream change stops the build instead of producing a
partial SUSFS integration.
"""
from pathlib import Path

# file -> (number of rejected hunks, text that identifies them)
EXPECTED = {
    "fs/namespace.c": (2, ("CL_COPY_MNT_NS BIT(25)", "bypass_orig_flow:")),
    "fs/super.c": (1, ("susfs_is_sdcard_android_data_not_decrypted",)),
    "fs/proc/cmdline.c": (1, ("susfs_spoof_cmdline_or_bootconfig(m);",)),
    "fs/proc/task_mmu.c": (1, ("ret = walk_page_range(start_vaddr, end, &pagemap_walk);",)),
    "kernel/sys.c": (1, ("susfs_spoof_uname(&tmp);",)),
}


def insert(name, anchor, new, before=False):
    path = Path(name)
    text = path.read_text()
    if text.count(anchor) != 1:
        raise SystemExit(f"::error::{name}: expected one anchor {anchor!r}, found {text.count(anchor)}.")
    path.write_text(text.replace(anchor, new + anchor if before else anchor + new, 1))


rejects = {p.as_posix()[:-4]: p for p in Path(".").rglob("*.rej")}
if set(rejects) != set(EXPECTED):
    raise SystemExit(f"::error::Unexpected set of rejected files: {sorted(rejects)}")
for name, (hunks, markers) in EXPECTED.items():
    text = rejects[name].read_text()
    found = sum(line.startswith("@@ ") for line in text.splitlines())
    if found != hunks or not all(marker in text for marker in markers):
        raise SystemExit(f"::error::{name}: rejected hunks changed upstream.\n{text}")

DECLS = (
    "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
    "extern bool susfs_is_current_ksu_domain(void);\n"
    "extern struct static_key_true susfs_is_sdcard_android_data_not_decrypted;\n"
)
INCLUDE = "#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#endif\n"

insert("fs/namespace.c", '#include "pnode.h"\n', INCLUDE, before=True)
insert("fs/namespace.c", "/* Maximum number of mounts in a mount namespace */\n",
       DECLS + "#define CL_COPY_MNT_NS BIT(25) /* used by copy_mnt_ns() */\n#endif\n\n",
       before=True)
# Linux 4.19 allocates new mounts in vfs_create_mount().
insert("fs/namespace.c", '\tmnt = alloc_vfsmnt(fc->source ?: "none");\n',
       "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
       "\tif (static_branch_unlikely(&susfs_is_sdcard_android_data_not_decrypted) &&\n"
       "\t    susfs_is_current_ksu_domain()) {\n"
       '\t\tmnt = susfs_alloc_non_unshare_ksu_vfsmnt(fc->source ?: "none");\n'
       "\t\tgoto bypass_orig_flow;\n"
       "\t}\n"
       "#endif\n", before=True)
insert("fs/namespace.c", '\tmnt = alloc_vfsmnt(fc->source ?: "none");\n',
       "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\nbypass_orig_flow:\n#endif\n")

insert("fs/super.c", '#include "internal.h"\n', INCLUDE, before=True)
insert("fs/super.c", "static int thaw_super_locked(struct super_block *sb);\n",
       DECLS + "#endif\n\n", before=True)

insert("fs/proc/cmdline.c", "static int cmdline_proc_show(struct seq_file *m, void *v)\n",
       "#ifdef CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG\n"
       "extern struct static_key_false susfs_is_fake_cmdline_or_bootconfig_buffer_set;\n"
       "extern void susfs_spoof_cmdline_or_bootconfig(struct seq_file *m);\n"
       "#endif\n\n", before=True)
insert("fs/proc/cmdline.c", "static int cmdline_proc_show(struct seq_file *m, void *v)\n{\n",
       "#ifdef CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG\n"
       "\tif (static_branch_likely(&susfs_is_fake_cmdline_or_bootconfig_buffer_set)) {\n"
       "\t\tsusfs_spoof_cmdline_or_bootconfig(m);\n"
       "\t\tseq_putc(m, '\\n');\n"
       "\t\treturn 0;\n"
       "\t}\n"
       "#endif\n")

WALK = "\t\tret = walk_page_range(start_vaddr, end, &pagemap_walk);\n"
insert("fs/proc/task_mmu.c", WALK,
       "#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n"
       "\t\tvma = find_vma(mm, start_vaddr);\n"
       "\t\tif (vma && vma->vm_file && SUSFS_IS_INODE_SUS_MAP(file_inode(vma->vm_file)))\n"
       "\t\t\tgoto bypass_orig_flow;\n"
       "#endif\n", before=True)
insert("fs/proc/task_mmu.c", WALK,
       "#ifdef CONFIG_KSU_SUSFS_SUS_MAP\nbypass_orig_flow:\n#endif\n")

insert("kernel/sys.c", "SYSCALL_DEFINE1(newuname, struct new_utsname __user *, name)\n",
       "#ifdef CONFIG_KSU_SUSFS_SPOOF_UNAME\n"
       "extern struct static_key_false susfs_is_uname_spoof_buffer_set;\n"
       "extern void susfs_spoof_uname(struct new_utsname *tmp);\n"
       "#endif\n", before=True)
# Spoof before the release override for the BPF loaders, which must keep it.
insert("kernel/sys.c",
       "\tmemcpy(&tmp, utsname(), sizeof(tmp));\n"
       '\tif (!strncmp(current->comm, "bpfloader", 9) ||\n',
       "", before=True)
insert("kernel/sys.c", '\tif (!strncmp(current->comm, "bpfloader", 9) ||\n',
       "#ifdef CONFIG_KSU_SUSFS_SPOOF_UNAME\n"
       "\tif (static_branch_likely(&susfs_is_uname_spoof_buffer_set))\n"
       "\t\tsusfs_spoof_uname(&tmp);\n"
       "#endif\n", before=True)

for path in rejects.values():
    path.unlink()
print("SUSFS: all rejected hunks placed.")
