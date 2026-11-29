#!/usr/bin/env bash
set -euo pipefail
bundle=$(realpath "$1") out=$(realpath -m "$2") format=$3
mkdir -p "$out"
info="$bundle/build-info.json"
release=$(jq -er .kernelrelease "$info")
arch=$(jq -er .arch "$info")
deb=$(jq -er .deb_version "$info")
revision=${deb##*-}
[[ $release =~ ^[0-9][0-9a-zA-Z.+~-]+$ && $revision =~ ^[1-9][0-9]*$ ]]
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
scripts=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
for part in image headers; do
    dest="$stage/$part"
    mkdir -p "$dest/boot" "$dest/usr/lib/modules"
    package=("$bundle"/linux-"$part"-*.deb)
    [[ ${#package[@]} == 1 && $(dpkg-deb -f "${package[0]}" Architecture) == "$arch" ]]
    dpkg-deb -x "${package[0]}" "$stage/deb-$part"
    raw="$stage/deb-$part"
    modules="$raw/lib/modules/$release"
    if [[ ! -d $modules ]]; then modules="$raw/usr/lib/modules/$release"; fi
    [[ -d $modules ]]
    cp -a "$modules" "$dest/usr/lib/modules/"
    if [[ $part == headers ]]; then
        mkdir -p "$dest/usr/src"
        cp -a "$raw/usr/src/linux-headers-$release" "$dest/usr/src/"
        [[ $(<"$dest/usr/src/linux-headers-$release/include/config/kernel.release") == "$release" ]]
        ln -sfn "/usr/src/linux-headers-$release" "$dest/usr/lib/modules/$release/build"
    else
        cp -a "$raw/boot/." "$dest/boot/"
        [[ -s "$dest/boot/vmlinuz-$release" ]]
        if [[ -d $raw/usr/lib/linux-image-$release ]]; then cp -a "$raw/usr/lib/linux-image-$release" "$dest/usr/lib/"; fi
        cmp "$raw/boot/vmlinuz-$release" "$dest/boot/vmlinuz-$release"
    fi
done
cp "$info" "$out/input.json"
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct "$(jq -er .commit "$info")")
if [[ $format == tar || $format == all ]]; then
    tree="$stage/root"
    mkdir "$tree"
    cp -a "$stage/image/." "$tree/"
    cp -a "$stage/headers/." "$tree/"
    archive="$out/linux-$release-r$revision-$arch.tar.zst"
    tar -C "$tree" --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner -cf - . | zstd -T2 -6 -o "$archive"
    mkdir "$stage/unpacked"
    tar -xf "$archive" -C "$stage/unpacked"
    diff -qr --no-dereference "$tree" "$stage/unpacked"
fi
if [[ $format == rpm || $format == all ]]; then
    bash "$scripts/rpm.sh" "$stage" "$out" "$release" "$arch" "$revision"
fi
if [[ $format == pacman || ( $format == all && $arch == amd64 ) ]]; then
    bash "$scripts/pacman.sh" "$stage" "$out" "$release" "$arch" "$revision"
fi
(cd "$out" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
