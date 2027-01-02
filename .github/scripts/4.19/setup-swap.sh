#!/usr/bin/env bash
# Add a swap file so a Full LTO link can exceed physical RAM.
# SWAP_SIZE_GB is the requested size; it is reduced to keep free disk space.
set -euo pipefail

want_gb="${SWAP_SIZE_GB:-16}"
reserve_gb="${SWAP_DISK_RESERVE_GB:-10}"
swapfile="${SWAP_FILE:-/swapfile-lto}"

dir="$(dirname "$swapfile")"
free_gb=$(($(df --output=avail -B1G "$dir" | tail -n 1 | tr -d ' ')))
size_gb=$((free_gb - reserve_gb))
((size_gb > want_gb)) && size_gb=$want_gb

if ((size_gb < 1)); then
  echo "Swap: not enough free disk space on $dir (${free_gb} GB free), skipped."
  exit 0
fi

sudo swapoff "$swapfile" 2>/dev/null || true
sudo rm -f "$swapfile"
sudo fallocate -l "${size_gb}G" "$swapfile" || sudo dd if=/dev/zero of="$swapfile" bs=1M count=$((size_gb * 1024))
sudo chmod 600 "$swapfile"
sudo mkswap "$swapfile" >/dev/null
sudo swapon "$swapfile"

echo "Swap: added ${size_gb} GB at $swapfile"
swapon --show
free -m
