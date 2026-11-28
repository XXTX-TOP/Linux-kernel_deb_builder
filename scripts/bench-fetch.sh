#!/usr/bin/env bash
# Fetch one image from this repository and verify its release signature and identity.
set -euo pipefail
tag=$1 arch=$2 out=$3
key=$(realpath "$(dirname "$0")/../keys/release.asc")
[[ "$tag" =~ ^kernel-v([0-9]+\.[0-9]+(\.[0-9]+)?)-r([1-9][0-9]*)$ ]]
version=${BASH_REMATCH[1]} revision=${BASH_REMATCH[3]}
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
mkdir "$out"
cd "$out"
repo=${GITHUB_REPOSITORY:?}
gh release view "$tag" --repo "$repo" --json tagName,isDraft \
  | jq -e --arg tag "$tag" '.tagName==$tag and .isDraft==false' >/dev/null
meta="linux-xxtxtop-desktop_${version}-${revision}_${arch}.deb"
gh release download "$tag" --repo "$repo" -p SHA256SUMS -p SHA256SUMS.sig \
    -p "$meta" -p "build-info-$arch.json" -p "linux-image-*_${arch}.deb"
gpg --batch --yes --output release.gpg --dearmor "$key"
gpgv --keyring "$PWD/release.gpg" SHA256SUMS.sig SHA256SUMS
shopt -s nullglob
packages=(linux-image-*_"$arch".deb)
[[ ${#packages[@]} == 1 ]]
info="build-info-$arch.json"
for file in "$info" "$meta" "${packages[0]}"; do
    hash_line=$(sha256sum -- "$file")
    grep -Fxq -- "$hash_line" SHA256SUMS
done
[[ $(dpkg-deb -f "$meta" Package) == linux-xxtxtop-desktop && $(dpkg-deb -f "$meta" Version) == "$version-$revision" ]]
# An incremental publication can reuse a verified image from an earlier Debian revision.
deb_version=$(jq -er .deb_version "$info")
[[ "$deb_version" == "$version-"* && "${deb_version##*-}" =~ ^[1-9][0-9]*$ && "$deb_version" == "$version-${deb_version##*-}" ]]
jq -e --arg version "$version" --arg deb "$deb_version" --arg arch "$arch" \
    '.version==$version and .deb_version==$deb and .arch==$arch and .qemu_boot_passed==true' "$info" >/dev/null
release=$(jq -er '.kernelrelease | select(test("^[0-9][A-Za-z0-9.+_-]+$"))' "$info")
pkg=${packages[0]}
[[ $(dpkg-deb -f "$pkg" Package) == "linux-image-$release" &&
   $(dpkg-deb -f "$pkg" Architecture) == "$arch" &&
   $(dpkg-deb -f "$pkg" Version) == "$deb_version" ]]
dpkg-deb --fsys-tarfile "$pkg" | tar -xf - -O "./boot/vmlinuz-$release" > kernel
if [[ "$arch" == arm64 ]] && gzip -t kernel 2>/dev/null; then
    mv kernel kernel.gz
    gzip -d kernel.gz
fi
