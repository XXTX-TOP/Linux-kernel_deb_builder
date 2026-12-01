#!/usr/bin/env bash
set -euo pipefail
exec > /dev/ttyS1 2>&1
state=/var/lib/kernel-trial
mkdir -p "$state"
release=$(uname -r)
project=$(cat /usr/share/kernel-trial/release)
identity=$(bootc status --json | jq -er '.status.booted.image.imageDigest | select(test("^sha256:[a-f0-9]{64}$"))')
[[ -d /sys/firmware/efi ]]
if [[ ! -e $state/vendor ]]; then
    [[ $release != "$project" ]]
    printf '%s\n' "$release" "$identity" > "$state/vendor"
    mkdir -p /run/kernel-source
    mount -o ro LABEL=KERNELSOURCE /run/kernel-source
    ref=localhost/kernel-trial-project:verified
    skopeo copy --preserve-digests oci:/run/kernel-source/candidate "containers-storage:$ref" >/dev/null
    skopeo inspect --format '{{.Digest}}' "containers-storage:$ref" > "$state/candidate"
    if ! bootc switch --quiet --transport containers-storage "$ref" > "$state/switch.log" 2>&1; then
        cat "$state/switch.log"
        exit 1
    fi
    echo "XXTX_DEPLOY base $release $identity"
    systemctl --no-block reboot
elif [[ ! -e $state/updated ]]; then
    [[ $release == "$project" && $identity == "$(cat "$state/candidate")" && $identity != "$(tail -1 "$state/vendor")" ]]
    bootc rollback
    touch "$state/updated"
    echo "XXTX_DEPLOY updated $release $identity"
    systemctl --no-block reboot
else
    [[ $release == "$(head -1 "$state/vendor")" && $identity == "$(tail -1 "$state/vendor")" ]]
    echo "XXTX_DEPLOY rollback $release $identity"
    systemctl --no-block poweroff
fi
