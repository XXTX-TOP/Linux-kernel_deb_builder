#!/usr/bin/env bash
# One fast-forward update publishes both verified indexes and the pinned key.
set -euo pipefail
tag=$1
base=$PWD
stage=$(mktemp -d)
for arch in amd64 arm64; do
    bash scripts/alpine/verify-release.sh "$tag" "$arch" "$stage/$arch"
done
repo="$stage/repo"
git init -q -b alpine-feed "$repo"
git -C "$repo" remote add origin "https://github.com/$GITHUB_REPOSITORY.git"
git -C "$repo" config credential.helper '!gh auth git-credential'
refs=$(git -C "$repo" ls-remote --heads origin refs/heads/alpine-feed)
if [[ -n $refs ]]; then
    git -C "$repo" fetch -q --depth=1 origin refs/heads/alpine-feed
    git -C "$repo" checkout -q -B alpine-feed FETCH_HEAD
    previous=$(jq -er .tag "$repo/feed.json")
    [[ $previous =~ ^alpine-v[0-9]+\.[0-9]+(\.[0-9]+)?-r[1-9][0-9]*$ ]]
    if [[ $previous != "$tag" ]] && dpkg --compare-versions "${previous#alpine-v}" gt "${tag#alpine-v}"; then
        echo "Preserving newer rolling feed $previous" >&2; exit 1
    fi
fi
cd "$repo"
mkdir -p x86_64 aarch64
cp "$stage/amd64/Packages-x86_64.adb" x86_64/Packages.adb
cp "$stage/arm64/Packages-aarch64.adb" aarch64/Packages.adb
cp "$stage/amd64/feed.json" "$base/keys/xxtx-alpine.rsa.pub" .
git add x86_64 aarch64 feed.json xxtx-alpine.rsa.pub
git diff --cached --quiet && exit 0
git -c user.name=github-actions -c user.email='41898282+github-actions[bot]@users.noreply.github.com' commit -qm "chore(alpine): publish $tag"
git push origin HEAD:refs/heads/alpine-feed
