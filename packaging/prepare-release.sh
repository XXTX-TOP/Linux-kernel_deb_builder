#!/usr/bin/env bash
# Flatten validated build artifacts into immutable release assets and a flat APT repository.
set -euo pipefail
downloads=$1 out=$2 version=$3 revision=$4 commit=$5
[[ "$version" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ && "$revision" =~ ^[1-9][0-9]*$ ]]
mkdir "$out"
out=$(realpath "$out")
for arch in amd64 arm64; do
    bundle="$downloads/linux-$version-$arch"
    (cd "$bundle" && sha256sum -c SHA256SUMS)
    info="$bundle/build-info.json"
    jq -e --arg arch "$arch" --arg version "$version" --arg deb "$version-$revision" --arg commit "$commit" \
       '.arch==$arch and .version==$version and .deb_version==$deb and .commit==$commit and .qemu_boot_passed==true' "$info" >/dev/null
    release=$(jq -r .kernelrelease "$info")
    [[ "$release" =~ ^[0-9][a-z0-9.+-]+$ ]]
    cp "$info" "$out/build-info-$arch.json"
    cp "$bundle/kernel.config" "$out/kernel-$arch.config"
    cp "$bundle/boot.log" "$out/boot-$arch.log"
    deps=()
    for name in "linux-image-$release" "linux-headers-$release"; do
        package="$bundle/${name}_${version}-${revision}_${arch}.deb"
        [[ $(dpkg-deb -f "$package" Package) == "$name" &&
           $(dpkg-deb -f "$package" Version) == "$version-$revision" &&
           $(dpkg-deb -f "$package" Architecture) == "$arch" ]]
        cp "$package" "$out/"
        deps+=("$name (= $version-$revision)")
    done
    root=$(mktemp -d)
    mkdir "$root/DEBIAN"
    cat > "$root/DEBIAN/control" <<EOF
Package: linux-xxtxtop-desktop
Version: $version-$revision
Architecture: $arch
Maintainer: XXTX Linux Kernel <69441812+XXTX-TOP@users.noreply.github.com>
Section: kernel
Priority: optional
Depends: ${deps[0]}, ${deps[1]}
Description: XXTX desktop kernel image and matching headers
 Tracks the tested XXTX stable kernel for this architecture.
EOF
    dpkg-deb --root-owner-group --build "$root" "$out/" >/dev/null
    rm -rf -- "$root"
done
cd "$out"
apt-ftparchive packages . > Packages
gzip -n -c Packages > Packages.gz
apt-ftparchive -o APT::FTPArchive::Release::Origin=XXTX \
    -o APT::FTPArchive::Release::Label=XXTX-Linux-Kernel \
    -o 'APT::FTPArchive::Release::Architectures=amd64 arm64' release . > Release.tmp
mv Release.tmp Release
