#!/usr/bin/env bash
# Download the small signed catalog, authenticate the fixed release and each architecture's native index.
set -euo pipefail
tag=$1 arch=$2 dest=$3
[[ $tag =~ ^alpine-v[0-9]+\.[0-9]+(\.[0-9]+)?-r[1-9][0-9]*$ ]]
case "$arch" in amd64) machine=x86_64;; arm64) machine=aarch64;; *) exit 2;; esac
mkdir -p "$dest"
gh api "repos/$GITHUB_REPOSITORY/releases/tags/$tag" | jq -e --arg tag "$tag" '.tag_name==$tag and .immutable and (.draft or .prerelease|not)' >/dev/null
for name in SHA256SUMS SHA256SUMS.sig feed.json "Packages-$machine.adb" xxtx-alpine.rsa.pub; do
    curl --disable --proto '=https' --proto-redir '=https' -fsSL --retry 4 --max-time 120 --max-filesize 4194304 \
        "https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/$name" -o "$dest/$name"
done
gpg --batch --dearmor -o "$dest/project.gpg" keys/release.asc
(cd "$dest" && gpgv --keyring ./project.gpg SHA256SUMS.sig SHA256SUMS && for name in feed.json "Packages-$machine.adb" xxtx-alpine.rsa.pub; do
    sha256sum "$name" | grep -Fx -f - SHA256SUMS
done)
cmp keys/xxtx-alpine.rsa.pub "$dest/xxtx-alpine.rsa.pub"
jq -e --arg tag "$tag" --arg repo "$GITHUB_REPOSITORY" --arg arch "$arch" '
    .tag==$tag and .repository==$repo and (.architectures[$arch].kernelrelease|type=="string")' "$dest/feed.json" >/dev/null
