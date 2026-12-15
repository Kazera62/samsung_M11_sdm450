from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()

# Current BakaSU uses -f $(srctree)/Makefile; older revisions
# used -C. Match the MAKE invocation prefix to support both.
old = '$(shell $(MAKE) -s'
# Without the inherited flags the sub-make must be a normal
# out-of-tree invocation (-C source O=output). Running the source
# Makefile from the output directory cannot find scripts/Makefile.*,
# so headers_install fails and BakaSU silently disables preinit.
new = '$(shell env -u MAKEFLAGS -u MFLAGS -u KBUILD_SRC $(MAKE) -s -j1'
old_tree = ' -f $(srctree)/Makefile '
new_tree = ' -C $(abspath $(srctree)) O=$(abspath $(objtree)) '

if new in source:
    if source.count(new) != 1:
        raise SystemExit("Expected exactly one patched BakaSU headers_install sub-make.")
    print("BakaSU headers_install already runs serially without inherited jobserver flags.")
elif old in source:
    if source.count(old) != 1:
        raise SystemExit("Expected exactly one BakaSU headers_install sub-make.")
    source = source.replace(old, new, 1)
    if source.count(new + old_tree) == 1:
        source = source.replace(new + old_tree, new + new_tree, 1)
    if not source.split(new, 1)[1].startswith((new_tree, ' -C ')):
        raise SystemExit(
            "BakaSU preinit runner has an unsupported headers_install command; no edit applied."
        )
    path.write_text(source)
    print("BakaSU headers_install now runs serially without inherited jobserver flags.")
else:
    raise SystemExit(
        "BakaSU preinit runner has an unsupported headers_install command; no edit applied."
    )

final_source = path.read_text()
if final_source.count(new) != 1:
    raise SystemExit("BakaSU jobserver compatibility change was not retained.")
