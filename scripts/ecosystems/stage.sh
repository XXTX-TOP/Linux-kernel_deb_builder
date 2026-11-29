#!/usr/bin/env bash
# Keep distribution-specific builders on the same authenticated runtime payload.
set -euo pipefail
bundle=$(realpath "$1") stage=$(realpath -m "$2")
mkdir -p "$stage/raw" "$stage/root/boot" "$stage/root/lib/modules"
info="$bundle/build-info.json"
release=$(jq -er .kernelrelease "$info")
version=$(jq -er .version "$info")
arch=$(jq -er .arch "$info")
revision=$(jq -er '.deb_version|split("-")|last' "$info")
[[ $release =~ ^[0-9][A-Za-z0-9.+_-]*$ && $version =~ ^[0-9]+(\.[0-9]+){1,2}$ && $revision =~ ^[0-9]+$ ]]
[[ $arch == amd64 || $arch == arm64 ]]
image=("$bundle"/linux-image-*.deb)
[[ ${#image[@]} == 1 && $(dpkg-deb -f "${image[0]}" Architecture) == "$arch" ]]
dpkg-deb -x "${image[0]}" "$stage/raw"
modules="$stage/raw/lib/modules/$release"
[[ -d $modules ]] || modules="$stage/raw/usr/lib/modules/$release"
cp -a "$modules" "$stage/root/lib/modules/"
rm -f "$stage/root/lib/modules/$release/build" "$stage/root/lib/modules/$release/source"
cp -a "$stage/raw/boot/." "$stage/root/boot/"
if [[ -d "$stage/raw/usr/lib/linux-image-$release" ]]; then
    mkdir -p "$stage/root/usr/lib"
    cp -a "$stage/raw/usr/lib/linux-image-$release" "$stage/root/usr/lib/"
fi
[[ -s "$stage/root/boot/vmlinuz-$release" && -f "$stage/root/lib/modules/$release/modules.builtin" ]]
cp "$info" "$stage/input.json"
cp "$bundle/kernel.config" "$stage/kernel.config"
# Common archive used as a local Gentoo distfile and a Nix path input.
tar -C "$stage/root" --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -cf - . |
    gzip -1n > "$stage/linux-runtime.tar.gz"
