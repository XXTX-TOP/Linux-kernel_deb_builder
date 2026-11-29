#!/usr/bin/env bash
# Call with the same make command and toolchain used to build the target.
set -euo pipefail
out=$1 arch=$2
shift 2
# kernelrelease is a no-sync-config target. An earlier defconfig can leave
# include/config/auto.conf describing the base rather than the merged profile.
"$@" -s syncconfig >&2
suffix=$(sed -n 's/^CONFIG_LOCALVERSION="\(.*\)"$/\1/p' "$out/.config")
release=$("$@" -s kernelrelease)
if [[ $suffix != "-$arch-xxtxtop"* || $release != *"$suffix" || ! $release =~ ^[0-9][A-Za-z0-9._+~-]*$ ]]; then
    printf '[E3001] Kernel release %s does not match %s configuration suffix <%s>\n' "$release" "$arch" "$suffix" >&2
    exit 1
fi
printf '%s\n' "$release"
