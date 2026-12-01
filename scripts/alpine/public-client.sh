#!/bin/sh
set -eu
arch=$(apk --print-arch)
case "$1" in *-"$arch".adb) repo="ndx $1";; *) repo="v3 $1";; esac
cp /project-key/xxtx-alpine.rsa.pub /etc/apk/keys/
mkdir -p /etc/apk/repositories.d
echo "$repo" > /etc/apk/repositories.d/xxtx.list
apk update
apk add "linux-xxtxtop=$2" kmod libarchive-tools
release=$3
test -s "/boot/vmlinuz-$release" && test -s "/boot/initramfs-$release"
bsdtar -tf "/boot/initramfs-$release" > /tmp/members
grep -Ex '(\./)?init' /tmp/members
mkdir /tmp/mod
printf 'obj-m := probe.o\n' > /tmp/mod/Kbuild
printf '#include <linux/module.h>\nMODULE_LICENSE("GPL");\n' > /tmp/mod/probe.c
make -C "/lib/modules/$release/build" M=/tmp/mod modules
magic=$(modinfo -F vermagic /tmp/mod/probe.ko)
test "${magic%% *}" = "$release"
apk del linux-xxtxtop
test ! -e "/boot/vmlinuz-$release" && test ! -e "/boot/initramfs-$release"
