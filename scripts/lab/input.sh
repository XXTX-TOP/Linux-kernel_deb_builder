#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
[[ $LEVEL == L3 || $LEVEL == L4 ]]
[[ $ARCH == amd64 || $ARCH == arm64 ]]
[[ $PROFILE == generic || $PROFILE == balanced || $PROFILE == minimal ]]
[[ $(dpkg --print-architecture) == "$ARCH" ]]
if [[ -n ${SOURCE_REF:-} ]]; then
    LAB_BUNDLE_DIR="$PWD/bundle" bash "$root/scripts/bench-fetch.sh" "$SOURCE_REF" "$ARCH" verified "$PROFILE"
else
    [[ -n $VERSION ]]
    (
        cd bundle
        sha256sum --strict -c SHA256SUMS
        jq -e --arg v "$VERSION" --arg a "$ARCH" --arg p "$PROFILE" --arg sha "$GITHUB_SHA" \
            '.version==$v and .arch==$a and .profile==$p and .tested_commit==$sha and
             .qemu_boot_passed==true and .compatibility_passed==true' build-info.json >/dev/null
        /usr/bin/python3 -m jsonschema --instance build-info.json "$root/schemas/build-info.schema.json"
        bash "$root/scripts/check-packages.sh" "$PWD" "$(jq -er .kernelrelease build-info.json)" "$ARCH" "$(jq -er .deb_version build-info.json)"
    )
fi
