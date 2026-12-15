from pathlib import Path
import re

action_path = Path(".github/workflows/patch-susfs/action.yml")
action = action_path.read_text()
version_pattern = re.compile(r'(?m)^([ \t]*)SUSFS_VERSION="[^"]+"$')
action, version_count = version_pattern.subn(
    r'\1SUSFS_VERSION="${SUSFS_VERSION:?SUSFS_VERSION not detected}"',
    action,
)
if version_count != 1:
    raise SystemExit(f"Expected one upstream SUSFS version assignment, found {version_count}.")

old_cleanup = r'find . -type f \( -name "*.rej" -o -name "*.orig" \) -delete'
if action.count(old_cleanup) != 1:
    raise SystemExit("Expected one upstream rejected-hunk cleanup command.")
action = action.replace(old_cleanup, 'find . -type f -name "*.orig" -delete', 1)
action_path.write_text(action)
print("SUSFS action now reports the detected patch version and preserves .rej files for validation.")
