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
bash /checks/check-rpm-install.sh "$kernel"
dnf -y --disablerepo='*' --setopt=clean_requirements_on_remove=False remove "kernel-xxtxtop-$kernel-devel" "kernel-xxtxtop-$kernel"
[[ ! -e /boot/vmlinuz-$kernel && ! -e /boot/initramfs-$kernel.img && ! -e /usr/lib/modules/$kernel/build ]]
printf 'XXTX_RPM_VERIFIED %s\n' "$kernel"
