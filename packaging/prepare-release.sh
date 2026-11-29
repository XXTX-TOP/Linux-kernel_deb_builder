#!/usr/bin/env bash
# Flatten validated build artifacts into immutable release assets and a flat APT repository.
set -euo pipefail
if [[ $# != 5 ]]; then
    echo "Usage: $0 DOWNLOADS OUTPUT VERSION REVISION COMMIT" >&2
    exit 2
fi
repo=$(cd "$(dirname "$0")/.." && pwd)
downloads=$1 out=$2 version=$3 revision=$4 commit=$5
[[ "$version" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ && "$revision" =~ ^[1-9][0-9]*$ ]]
[[ -d "$downloads" && "$commit" =~ ^[0-9a-f]{40}$ ]]
destination=$(realpath -m "$out")
[[ ! -e "$destination" ]]
stage=$(mktemp -d "$(dirname "$destination")/.prepare-release.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
mkdir "$stage/assets"
out="$stage/assets"
for arch in amd64 arm64; do
    bundle="$downloads/linux-$version-$arch"
    (cd "$bundle" && sha256sum -c SHA256SUMS)
    info="$bundle/build-info.json"
    jq -e --arg arch "$arch" --arg version "$version" --arg commit "$commit" \
       '.arch==$arch and .version==$version and .tested_commit==$commit and .profile=="generic" and
        (.distribution // "upstream")=="upstream" and (.hardware // "generic")=="generic" and
        (.compiler | startswith("gcc ")) and .qemu_boot_passed==true and .compatibility_passed==true' "$info" >/dev/null
    release=$(jq -r .kernelrelease "$info")
    [[ "$release" =~ ^[0-9][a-z0-9.+-]+$ ]]
    cp "$info" "$out/build-info-$arch.json"
    cp "$bundle/kernel.config" "$out/kernel-$arch.config"
    cp "$bundle/boot.log" "$out/boot-$arch.log"
    cp "$bundle/compatibility.log" "$out/compatibility-$arch.log"
    cp "$bundle/config-features.tsv" "$out/features-$arch.tsv"
    compiled=$(jq -r .deb_version "$info")
    [[ "$compiled" == "$version-"* && "${compiled##*-}" =~ ^[0-9]+$ ]]
    dpkg --compare-versions "$compiled" le "$version-$revision"
    deps=()
    for name in "linux-image-$release" "linux-headers-$release"; do
        package="$bundle/${name}_${compiled}_${arch}.deb"
        [[ $(dpkg-deb -f "$package" Package) == "$name" &&
           $(dpkg-deb -f "$package" Version) == "$compiled" &&
           $(dpkg-deb -f "$package" Architecture) == "$arch" ]]
        cp "$package" "$out/"
        deps+=("$name (= $compiled)")
    done
    root="$stage/meta-$arch"
    mkdir -p "$root/DEBIAN"
    cat > "$root/DEBIAN/control" <<EOF
Package: linux-xxtxtop-desktop
Version: $version-$revision
Architecture: $arch
Maintainer: XXTX Linux Kernel <69441812+XXTX-TOP@users.noreply.github.com>
Section: kernel
Priority: optional
Depends: ${deps[0]}, ${deps[1]}, xkernel (= $version-$revision)
Description: XXTX desktop kernel image and matching headers
 Tracks the tested XXTX stable kernel for this architecture.
EOF
    dpkg-deb --root-owner-group --build "$root" "$out/" >/dev/null
done
bash "$repo/packaging/build-xkernel.sh" "$out" "$version-$revision"
cd "$out"
apt-ftparchive packages . > Packages
gzip -n -c Packages > Packages.gz
apt-ftparchive -o APT::FTPArchive::Release::Origin=XXTX \
    -o APT::FTPArchive::Release::Label=XXTX-Linux-Kernel \
    -o 'APT::FTPArchive::Release::Architectures=amd64 arm64' release . > Release.tmp
mv Release.tmp Release
mv -T "$out" "$destination"
