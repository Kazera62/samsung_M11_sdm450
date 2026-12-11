#!/usr/bin/env bash
# Install a host `ld` wrapper into $GITHUB_WORKSPACE/host-tool-bin.
# Host tools use the runner linker (the toolchain's GNU ld may be too old for the
# host glibc), while ARM32 vDSO linking (-m armelf_linux_eabi) is routed to the
# ARM cross-linker.
set -euo pipefail

mkdir -p "$GITHUB_WORKSPACE/host-tool-bin"
cat > "$GITHUB_WORKSPACE/host-tool-bin/ld" <<'LD_WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
args=("$@")
for ((i=0; i<${#args[@]}; i++)); do
  if [[ "${args[i]}" == "-m" && $((i+1)) -lt ${#args[@]} && "${args[i+1]}" == "armelf_linux_eabi" ]] || [[ "${args[i]}" == "-marmelf_linux_eabi" ]]; then
    prefix="${CROSS_COMPILE_ARM32:-}"
    # Prefer ld.bfd: the ARM32 default ld may be Gold, which breaks vDSO objcopy.
    for candidate in "${prefix}ld.bfd" "${prefix}ld"; do
      [[ -n "$prefix" ]] || continue
      resolved="$(command -v "$candidate" 2>/dev/null || true)"
      if [[ -n "$resolved" && -x "$resolved" && "$resolved" != "$0" ]]; then
        exec "$resolved" "$@"
      fi
    done
    arm32_ld="$GITHUB_WORKSPACE/gcc-32/bin/arm-linux-androideabi-ld.bfd"
    if [[ -x "$arm32_ld" ]]; then exec "$arm32_ld" "$@"; fi
    echo "::error::ARM32 vDSO linking requested, but no ARM cross-linker was found." >&2
    exit 127
  fi
done
exec /usr/bin/ld "$@"
LD_WRAPPER
chmod +x "$GITHUB_WORKSPACE/host-tool-bin/ld"
