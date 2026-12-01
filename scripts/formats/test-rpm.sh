#!/usr/bin/env bash
# This runs under Docker against the distribution's own DNF, dracut and kmod.
set -euo pipefail
[[ -e /.dockerenv ]]
root=/bundle
kernel=$(cat /kernelrelease)
cd "$root"
sha256sum -c SHA256SUMS
cat /etc/os-release
pkgs=(rpm/*.rpm)
[[ ${#pkgs[@]} == 2 ]]
dnf -y --disablerepo='*' --repofrompath=xxtx,file:///bundle/rpm --enablerepo=xxtx --setopt=xxtx.gpgcheck=0 list available "kernel-xxtxtop-*"
bash /dnf-install.sh "$DISTRO" xxtx --repofrompath=xxtx,file:///bundle/rpm --setopt=xxtx.gpgcheck=0 install "kernel-xxtxtop-$kernel" "kernel-xxtxtop-$kernel-devel" gcc make kmod elfutils-libelf-devel
rpm -qf "/boot/vmlinuz-$kernel" "/usr/src/linux-headers-$kernel/Makefile"
bash /verify.sh "$kernel"
[[ -s /boot/initramfs-$kernel.img ]]
lsinitrd "/boot/initramfs-$kernel.img" > /tmp/dracut-contents
grep -Eq '(^|/)init([[:space:]]|$)|[[:space:]]init([[:space:]]|$)' /tmp/dracut-contents
mod=$(mktemp -d)
printf 'obj-m := xxtx_check.o\n' > "$mod/Kbuild"
cat > "$mod/xxtx_check.c" <<'MODULE'
#include <linux/module.h>
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("XXTX external module installation check");
MODULE
make -C "/usr/lib/modules/$kernel/build" M="$mod" modules
[[ $(modinfo -F vermagic "$mod/xxtx_check.ko" | cut -d' ' -f1) == "$kernel" ]]
dnf -y --disablerepo='*' --setopt=clean_requirements_on_remove=False remove "kernel-xxtxtop-$kernel-devel" "kernel-xxtxtop-$kernel"
[[ ! -e /boot/vmlinuz-$kernel && ! -e /boot/initramfs-$kernel.img && ! -e /usr/lib/modules/$kernel/build ]]
printf 'XXTX_RPM_VERIFIED %s\n' "$kernel"
