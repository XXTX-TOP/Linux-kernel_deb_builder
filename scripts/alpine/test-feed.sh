#!/usr/bin/env bash
set -euo pipefail
[[ $(dpkg --print-architecture) == "$ARCH" ]]
machine=$(uname -m)
if [[ $1 == staged ]]; then
    src=feed
    cp "stage/Packages-$machine.adb" "feed/Staged-$machine.adb"
else
    src=verified
    bash scripts/alpine/verify-release.sh "$TAG" "$ARCH" verified
fi
case $1 in
    staged) url="/bundle/Staged-$machine.adb";;
    fixed) url="https://github.com/$GITHUB_REPOSITORY/releases/download/$TAG/Packages-$machine.adb";;
    rolling) url="https://raw.githubusercontent.com/$GITHUB_REPOSITORY/alpine-feed";;
    *) exit 2;;
esac
version=${TAG#alpine-v}
release=$(jq -er --arg arch "$ARCH" '.architectures[$arch].kernelrelease' "$src/feed.json")
docker run --rm -v "$PWD/$src:/bundle:ro" -v "$PWD/keys:/project-key:ro" -v "$PWD/scripts/alpine:/scripts:ro" "$ALPINE_IMAGE" \
    sh /scripts/public-client.sh "$url" "$version" "$release"
