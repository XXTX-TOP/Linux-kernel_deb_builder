#!/usr/bin/env bash
# Runs inside the disposable installer guest. Never runs on the runner or workstation.
set -eu
exec > /dev/ttyS0 2>&1
target=/dev/disk/by-id/virtio-XXTX-INSTALL-TARGET
[[ $(systemd-detect-virt) == kvm || $(systemd-detect-virt) == qemu ]]
[[ $(readlink -f "$target") == /dev/vdb && $(lsblk -dnro SERIAL "$target") == XXTX-INSTALL-TARGET ]]
source /etc/os-release
echo "XXTX_INSTALLER $ID $VERSION_ID target=$target"
if [[ $ID == openkylin ]]; then
    file=/var/log/installer/ky-installer.cfg
    if [[ -f "$file" ]]; then
        sed -i -E 's#^devpath=.*#devpath=/dev/vdb#; s/^reboot=.*/reboot=1/; s/^autologin=.*/autologin=1/' "$file"
    fi
fi
# The native GUI and partitioning backend still own installation. Export progress for headless diagnosis.
for ((n=0; n<120; n++)); do
    echo "XXTX_INSTALL_PROGRESS $n"
    lsblk -or NAME,SIZE,FSTYPE,MOUNTPOINT,SERIAL | head -18
    ps -eo comm | grep -Ei 'install|parted|squash|ostree|grub' | sort -u | head -18 || true
    find /var/log/installer /var/log/deepin-installer /tmp /var/log -maxdepth 2 -type f \
        \( -iname '*installer*.log' -o -name 'install.log' -o -name 'installer-log' \) 2>/dev/null | sort -u |
        while IFS= read -r log; do
            echo "installer log: $log"
            tail -4 "$log" | grep -Eiv 'password|passwd|crypt|token|credential' || true
        done
    sleep 15
done
