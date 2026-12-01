#!/usr/bin/env bash
# Exercise the signed public feed in the distribution's pinned native image.
set -euo pipefail
cat /etc/os-release
rpm --import /project-key.asc
project="xxtx-$RPM_ARCH"
packages=("kernel-xxtxtop-$KREL" "kernel-xxtxtop-$KREL-devel")
if [[ $DISTRO == openSUSE-* ]]; then
    zypper --non-interactive refresh "$project"
    zypper --non-interactive install gcc make kmod libelf1
    zypper --non-interactive install --from "$project" "${packages[@]}"
else
    dnf -y --repo="$project" makecache
    bash /checks/dnf-install.sh "$DISTRO" "$project" install gcc make kmod elfutils-libelf "${packages[@]}"
fi
bash /checks/check-rpm-install.sh "$KREL"
if [[ $DISTRO == openSUSE-* ]]; then
    zypper --non-interactive remove "${packages[@]}"
else
    dnf -y --setopt=clean_requirements_on_remove=False remove "${packages[@]}"
fi
[[ ! -e /boot/vmlinuz-$KREL && ! -e /boot/initramfs-$KREL.img && ! -e /usr/lib/modules/$KREL/build ]]
