#!/usr/bin/env bash
# Apply the NetHunter Wi-Fi injection and HID gadget patches (Linux 4.9).
set -euo pipefail
cd "$GITHUB_WORKSPACE/device_kernel"

apply_patch() {
  local file="$1" label="$2"
  test -s "$file" || {
    echo "::error::NetHunter is enabled, but $file is missing."
    exit 1
  }
  if git apply --check "$file"; then
    git apply "$file"
    echo "Applied $label."
  elif git apply --reverse --check "$file"; then
    echo "$label is already applied; skipping."
  else
    echo "::error::The $label does not match this source revision."
    echo "::error::Patch was not forced; inspect the failed hunk before continuing."
    exit 1
  fi
}

apply_patch "patches/nethunter/kali-wifi-injection-4.9.patch" "Kali Linux 4.9 Wi-Fi injection patch"
apply_patch "patches/nethunter/usb-hidg-linux-4.9.patch" "Linux 4.9 HID gadget diagnostics patch"
