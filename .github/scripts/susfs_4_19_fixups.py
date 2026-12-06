#!/usr/bin/env python3
"""Apply the SuSFS hunks that do not fit this 4.19 tree (fs_context backport,
5.x-style mmap locking, Android cmdline handling) after the generic
susfs_patch_to_4.19.patch has been applied.

Every edit is anchored on existing code and the script aborts when an anchor
is missing, so an upstream change can never be skipped silently.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, steps):
    path = root / rel
    text = path.read_text()
    for marker, old, new in steps:
        if marker in text:
            continue
        if text.count(old) != 1:
            sys.exit(f"[-] {rel}: anchor not found exactly once: {old.splitlines()[0]!r}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"[+] {rel}")


edit("kernel/sys.c", [
    ("susfs_is_uname_spoof_buffer_set;", "SYSCALL_DEFINE1(newuname, struct new_utsname __user *, name)\n{",
     "#ifdef CONFIG_KSU_SUSFS_SPOOF_UNAME\n"
     "extern struct static_key_false susfs_is_uname_spoof_buffer_set;\n"
     "extern void susfs_spoof_uname(struct new_utsname* tmp);\n"
     "#endif\n"
     "SYSCALL_DEFINE1(newuname, struct new_utsname __user *, name)\n{"),
    ("susfs_spoof_uname(&tmp);", "\t}\n\tup_read(&uts_sem);\n\tif (copy_to_user(name, &tmp, sizeof(tmp)))\n\t\treturn -EFAULT;\n\n\tif (override_release(name->release, sizeof(name->release)))",
     "\t}\n"
     "#ifdef CONFIG_KSU_SUSFS_SPOOF_UNAME\n"
     "\tif (static_branch_likely(&susfs_is_uname_spoof_buffer_set))\n"
     "\t\tsusfs_spoof_uname(&tmp);\n"
     "#endif\n"
     "\tup_read(&uts_sem);\n\tif (copy_to_user(name, &tmp, sizeof(tmp)))\n\t\treturn -EFAULT;\n\n\tif (override_release(name->release, sizeof(name->release)))"),
])

edit("fs/super.c", [
    ("extern bool susfs_is_current_ksu_domain(void);", '#include <linux/fs_context.h>\n#include "internal.h"\n',
     '#include <linux/fs_context.h>\n'
     '#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#endif // #ifdef CONFIG_KSU_SUSFS\n'
     '#include "internal.h"\n\n'
     '#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n'
     'extern bool susfs_is_current_ksu_domain(void);\n'
     'extern struct static_key_true susfs_is_sdcard_android_data_not_decrypted;\n'
     '#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n'),
])

edit("fs/proc/cmdline.c", [
    ("susfs_is_fake_cmdline_or_bootconfig_buffer_set;", "static int cmdline_proc_show(struct seq_file *m, void *v)\n{\n",
     "#ifdef CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG\n"
     "extern struct static_key_false susfs_is_fake_cmdline_or_bootconfig_buffer_set;\n"
     "extern void susfs_spoof_cmdline_or_bootconfig(struct seq_file *m);\n"
     "#endif\n\n"
     "static int cmdline_proc_show(struct seq_file *m, void *v)\n{\n"
     "#ifdef CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG\n"
     "\tif (static_branch_likely(&susfs_is_fake_cmdline_or_bootconfig_buffer_set)) {\n"
     "\t\tsusfs_spoof_cmdline_or_bootconfig(m);\n"
     "\t\tseq_putc(m, '\\n');\n"
     "\t\treturn 0;\n"
     "\t}\n"
     "#endif\n"),
])

edit("fs/proc/task_mmu.c", [
    ("bypass_orig_flow:", "\t\tret = walk_page_range(start_vaddr, end, &pagemap_walk);\n\t\tmmap_read_unlock(mm);",
     "#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n"
     "\t\tvma = find_vma(mm, start_vaddr);\n"
     "\t\tif (vma && vma->vm_file && SUSFS_IS_INODE_SUS_MAP(file_inode(vma->vm_file)))\n"
     "\t\t\tgoto bypass_orig_flow;\n"
     "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MAP\n"
     "\t\tret = walk_page_range(start_vaddr, end, &pagemap_walk);\n"
     "#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n"
     "bypass_orig_flow:\n"
     "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MAP\n"
     "\t\tmmap_read_unlock(mm);"),
])

edit("fs/namespace.c", [
    ("#include <linux/susfs_def.h>", '#include <linux/fs_context.h>\n\n#include "pnode.h"\n',
     '#include <linux/fs_context.h>\n'
     '#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#endif // #ifdef CONFIG_KSU_SUSFS\n\n'
     '#include "pnode.h"\n'),
    ("#define CL_COPY_MNT_NS BIT(25)", "/* Maximum number of mounts in a mount namespace */\nunsigned int sysctl_mount_max",
     "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
     "extern bool susfs_is_current_ksu_domain(void);\n"
     "extern struct static_key_true susfs_is_sdcard_android_data_not_decrypted;\n\n"
     "#define CL_COPY_MNT_NS BIT(25) /* used by copy_mnt_ns() */\n\n"
     "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n\n"
     "/* Maximum number of mounts in a mount namespace */\nunsigned int sysctl_mount_max"),
    ("mnt = susfs_alloc_non_unshare_ksu_vfsmnt(fc->source", '\tmnt = alloc_vfsmnt(fc->source ?: "none");\n\tif (!mnt)\n\t\treturn ERR_PTR(-ENOMEM);\n\n\tif (fc->fs_type->alloc_mnt_data) {',
     "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
     "\t// - We will just stop checking for ksu process if /sdcard/Android is accessible,\n"
     "\t//   for the sake of performance\n"
     "\tif (static_branch_unlikely(&susfs_is_sdcard_android_data_not_decrypted)) {\n"
     "\t\tif (susfs_is_current_ksu_domain()) {\n"
     "\t\t\tmnt = susfs_alloc_non_unshare_ksu_vfsmnt(fc->source ?: \"none\");\n"
     "\t\t\tgoto bypass_orig_flow;\n"
     "\t\t}\n"
     "\t}\n"
     "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n\n"
     '\tmnt = alloc_vfsmnt(fc->source ?: "none");\n\n'
     "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
     "bypass_orig_flow:\n"
     "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
     "\tif (!mnt)\n\t\treturn ERR_PTR(-ENOMEM);\n\n\tif (fc->fs_type->alloc_mnt_data) {"),
])
