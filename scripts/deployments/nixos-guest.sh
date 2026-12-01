#!/usr/bin/env bash
set -euo pipefail
state=/var/lib/kernel-trial
mkdir -p "$state"
release=$(uname -r)
system=$(readlink -f /run/current-system)
profile=/nix/var/nix/profiles/system
[[ -d /sys/firmware/efi && $system == /nix/store/* ]]
if [[ ! -e $state/vendor ]]; then
    [[ $release != "$PROJECT_KERNEL" && -x $NEXT_SYSTEM/bin/switch-to-configuration ]]
    printf '%s\n' "$release" "$system" > "$state/vendor"
    echo "$NEXT_SYSTEM" > "$state/candidate"
    nix-env --profile "$profile" --set "$NEXT_SYSTEM"
    "$profile/bin/switch-to-configuration" boot
    echo "XXTX_DEPLOY base $release $system"
    systemctl --no-block reboot
elif [[ ! -e $state/updated ]]; then
    [[ $release == "$PROJECT_KERNEL" && $system == "$(cat "$state/candidate")" ]]
    nix-env --profile "$profile" --rollback
    [[ $(readlink -f "$profile") == "$(tail -1 "$state/vendor")" ]]
    "$profile/bin/switch-to-configuration" boot
    touch "$state/updated"
    echo "XXTX_DEPLOY updated $release $system"
    systemctl --no-block reboot
else
    [[ $release == "$(head -1 "$state/vendor")" && $system == "$(tail -1 "$state/vendor")" ]]
    echo "XXTX_DEPLOY rollback $release $system"
    systemctl --no-block poweroff
fi
