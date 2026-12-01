#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
# Debian slim omits documentation, but pve-manager configures its appliance
# catalog from a package-owned data file under /usr/share/doc.
printf 'path-include=/usr/share/doc/pve-manager/*\n' > /etc/dpkg/dpkg.cfg.d/zz-proxmox-lab
install -m 0644 /archive-key /usr/share/keyrings/proxmox-archive-keyring.gpg
echo 'deb [arch=amd64 signed-by=/usr/share/keyrings/proxmox-archive-keyring.gpg] http://download.proxmox.com/debian/pve trixie pve-no-subscription' > /etc/apt/sources.list.d/proxmox.list
apt-get -o Acquire::Retries=4 update
echo 'postfix postfix/main_mailer_type select Local only' | debconf-set-selections
mkdir -p /etc/initramfs-tools/conf.d
printf 'COMPRESS=gzip\n' > /etc/initramfs-tools/conf.d/compression
apt-get -y -o Acquire::Retries=4 --no-install-recommends install proxmox-ve systemd-sysv initramfs-tools grub2-common iproute2 curl ca-certificates /input/linux-image-*.deb
shopt -s nullglob
vendors=(/boot/vmlinuz-*-pve)
(( ${#vendors[@]} >= 1 ))
vendor=$(printf '%s\n' "${vendors[@]#/boot/vmlinuz-}" | sort -V | tail -1)
echo "$vendor" > /etc/proxmox-lab-vendor
for kernel in "$vendor" "$PROJECT_KERNEL"; do
    if [[ -s /boot/initrd.img-$kernel ]]; then mode=-u; else mode=-c; fi
    update-initramfs "$mode" -k "$kernel"
    test -s "/boot/initrd.img-$kernel"
done
owner=$(dpkg-query -S "/boot/vmlinuz-$vendor")
dpkg-query -W -f='${Package}\t${Version}\t${db:Status-Status}\n' proxmox-ve pve-manager "${owner%%:*}" "linux-image-$PROJECT_KERNEL" > /etc/proxmox-lab-packages
awk -F '\t' '$3 != "installed" {exit 1} END {if (NR != 4) exit 1}' /etc/proxmox-lab-packages
apt-get clean
rm -rf /var/lib/apt/lists/*
install -m 0755 /checks/guest.sh /usr/local/sbin/proxmox-lab-guest
install -m 0644 /checks/guest.service /etc/systemd/system/proxmox-lab.service
systemctl enable proxmox-lab.service
