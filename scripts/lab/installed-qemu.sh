#!/usr/bin/env bash
# Return QEMU's exit status and retain the first startup diagnostic if KVM is unavailable.
set -euo pipefail
stage=$1 limit=$2 accel=$3 out=$4
shift 4
SECONDS=0
trap 'printf "%s\n" "$SECONDS" > "$out/$stage-seconds.txt"' EXIT
serial="$out/$stage-serial.log"
if [[ $accel == kvm ]]; then
    runner=(qemu-system-x86_64)
    if [[ ${GITHUB_ACTIONS:-} == true ]] && kvm_gid=$(getent group kvm | cut -d: -f3) && [[ $kvm_gid =~ ^[0-9]+$ ]]; then
        runner=(sudo -n -- setpriv --reuid "$(id -u)" --regid "$kvm_gid" --init-groups --no-new-privs -- qemu-system-x86_64)
    fi
    rc=0
    timeout -k 15s "$limit" "${runner[@]}" -accel kvm -cpu host "$@" > "$serial" 2>&1 || rc=$?
    echo "$stage accelerator=kvm exit=$rc" >> "$out/media.txt"
    if [[ $rc != 1 ]] || ! grep -Eq '^qemu-system-x86_64: .*failed to initialize kvm:|^Could not access KVM kernel module:|^(sudo|setpriv): ' "$serial"; then
        exit "$rc"
    fi
    mv "$serial" "$out/$stage-kvm-startup.log"
fi
rc=0
timeout -k 15s "$limit" qemu-system-x86_64 -accel tcg -cpu max "$@" > "$serial" 2>&1 || rc=$?
echo "$stage accelerator=tcg exit=$rc" >> "$out/media.txt"
exit "$rc"
