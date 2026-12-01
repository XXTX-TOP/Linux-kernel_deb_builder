#!/usr/bin/env sh
# Runs in a network-isolated Alpine container with a short-lived read-only key mount.
set -eu
arch=$1 apk_arch=$2 tag=$3 base=$4
cd "/in/$arch"
version=$(jq -er .version input.json)
rev=$(jq -er '.deb_version|split("-")|last' input.json)
pkg="linux-xxtx-$(echo "$version"|tr . -)-generic"
private=/keys/xxtx-alpine.rsa
public=/project-key/xxtx-alpine.rsa.pub
openssl pkey -in "$private" -pubout | cmp "$public" -
mkdir -p /work/old-keys /work/pkg /work/project-key
cp "$public" /work/project-key/
set -- ./*.rsa.pub
test "$#" -eq 1
cp "$1" /work/old-keys/
for name in "$pkg" "$pkg-dev"; do
    file="$name-$version-r$rev.apk"
    apk --keys-dir /work/old-keys verify "$file"
    python3 /scripts/split-control.py "$file" /work/pkg
    abuild-sign -t RSA256 -k "$private" -p "$public" /work/pkg/control.gz
    cat /work/pkg/control.gz /work/pkg/payload.gz > "/out/${file%.apk}-$apk_arch.apk"
    apk --keys-dir /work/project-key verify "/out/${file%.apk}-$apk_arch.apk"
done
# A stable name lets apk upgrade move between upstream versions.
apk mkpkg --sign-key "$private" -I name:linux-xxtxtop -I "version:$version-r${tag##*-r}" -I "arch:$apk_arch" \
    -I "description:XXTX Linux kernel and development headers" -I license:GPL-2.0-only \
    -I "depends:$pkg=$version-r$rev $pkg-dev=$version-r$rev" -o "/out/linux-xxtxtop-$version-r${tag##*-r}-$apk_arch.apk"
apk mkndx --keys-dir /work/project-key --sign-key "$private" --pkgname-spec "$base/$tag/"'${name}-${version}-${arch}.apk' \
    -o "/out/Packages-$apk_arch.adb" /out/*-"$apk_arch".apk
apk --keys-dir /work/project-key verify "/out/Packages-$apk_arch.adb"
apk mkndx --keys-dir /work/project-key --sign-key "$private" --pkgname-spec '${name}-${version}-${arch}.apk' \
    -o "/stage/Packages-$apk_arch.adb" /out/*-"$apk_arch".apk
