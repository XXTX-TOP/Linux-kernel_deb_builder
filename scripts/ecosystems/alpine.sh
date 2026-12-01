#!/usr/bin/env bash
# Run inside the pinned native Alpine environment, with no Docker socket.
set -euo pipefail
apk add --no-cache alpine-sdk bash bc bison flex kmod mkinitfs elfutils-dev openssl-dev linux-headers \
    perl python3 rsync jq libelf elfutils zstd coreutils findutils libarchive-tools
release=$(jq -er .kernelrelease /stage/input.json)
version=$(jq -er .version /stage/input.json)
profile=$(jq -er .profile /stage/input.json)
revision=$(jq -er '.deb_version|split("-")|last' /stage/input.json)
clang_args=()
if grep -Fxq CONFIG_CC_IS_CLANG=y /stage/kernel.config; then apk add clang lld llvm; clang_args=(LLVM=1); fi
mkdir -p /work/build
cp /stage/kernel.config /work/build/.config
make -C /source O=/work/build "${clang_args[@]}" olddefconfig
make -C /source O=/work/build "${clang_args[@]}" -j"$(nproc)" scripts modules_prepare
python3 /scripts/musl-helpers.py "/headers/usr/src/linux-headers-$release" /work/build > /out/musl-helpers.txt
cat /out/musl-helpers.txt
adduser -D builder
addgroup builder abuild
mkdir -p /home/builder/package
cd /home/builder/package
pkg=linux-xxtx-${version//./-}-$profile
printf 'pkgname=%s\npkgver=%s\npkgrel=%s\narch=%s\nkernelrelease=%s\n' "$pkg" "$version" "$revision" "$(apk --print-arch)" "$release" > APKBUILD
cat /scripts/Alpine.APKBUILD >> APKBUILD
cat > "$pkg.post-install" <<HOOK
#!/bin/sh
set -eu
depmod -a '$release'
mkinitfs -o '/boot/initramfs-$release' '$release'
HOOK
cp "$pkg.post-install" "$pkg.post-upgrade"
cat > "$pkg.post-deinstall" <<HOOK
#!/bin/sh
rm -f '/boot/initramfs-$release'
HOOK
chmod +x "$pkg".post-*
chown -R builder:builder /home/builder/package
su builder -c 'abuild-keygen -an'
pub=(/home/builder/.abuild/*.rsa.pub)
cp "${pub[0]}" /etc/apk/keys/
su builder -c 'cd /home/builder/package && abuild -r'
repodir=$(find /home/builder/packages -name APKINDEX.tar.gz -printf '%h\n')
[[ -n $repodir && -s $repodir/APKINDEX.tar.gz ]]
cp "$repodir"/*.apk "$repodir/APKINDEX.tar.gz" "${pub[0]}" /out/
# Install through apk's signed repository index; require both image and development package.
repo=/work/repo
mkdir -p "$repo/$(apk --print-arch)"
cp "$repodir"/* "$repo/$(apk --print-arch)/"
apk add --repository "$repo" "$pkg=$version-r$revision" "$pkg-dev=$version-r$revision"
test -s "/boot/initramfs-$release"
bsdtar -tf "/boot/initramfs-$release" > /work/initramfs.list
grep -Ex '(\./)?init' /work/initramfs.list
mkdir /work/mod
printf 'obj-m := probe.o\n' > /work/mod/Kbuild
printf '#include <linux/module.h>\nMODULE_LICENSE("GPL");\n' > /work/mod/probe.c
make -C "/lib/modules/$release/build" "${clang_args[@]}" M=/work/mod modules
vermagic=$(modinfo -F vermagic /work/mod/probe.ko)
[[ ${vermagic%% *} == "$release" ]]
apk info -W "/boot/vmlinuz-$release"
apk del "$pkg-dev" "$pkg"
test ! -e "/boot/vmlinuz-$release" && test ! -e "/boot/initramfs-$release"
