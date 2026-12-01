#!/usr/bin/env bash
set -euo pipefail
fail() {
    echo "PVE_LAB_FAILURE line=$1 phase=$phase"
    systemctl --no-pager --full status pve-cluster pvedaemon pveproxy || true
    journalctl -b -u pve-cluster -u pvedaemon -u pveproxy --no-pager -n 65 || true
    sync
    systemctl --no-block poweroff
    exit 1
}
phase=$(cat /var/lib/proxmox-lab-phase)
trap 'fail "$LINENO"' ERR
read -r vendor < /etc/proxmox-lab-vendor
read -r project < /etc/proxmox-lab-project
kernel=$(uname -r)
[[ $(hostname -s) == pvelab ]]
case "$phase" in
    1|3) [[ $kernel == "$vendor" ]] ;;
    2) [[ $kernel == "$project" ]] ;;
    *) false ;;
esac
[[ -z $(grub-editenv /boot/grub/grubenv list | sed -n 's/^next_entry=//p') ]]
cat /etc/proxmox-lab-packages
systemctl is-active pve-cluster pvedaemon pveproxy
mountpoint -q /etc/pve
pveversion
pvesh get /nodes/pvelab/status --output-format json > /run/proxmox-lab-status
perl -MJSON::PP -0777 -ne 'exit !(decode_json($_)->{memory}->{total} > 0)' /run/proxmox-lab-status
curl --silent --show-error --fail --retry 8 --retry-connrefused --retry-delay 2 \
    --noproxy '*' --cacert /etc/pve/pve-root-ca.pem --resolve pvelab.example.test:8006:127.0.0.1 \
    https://pvelab.example.test:8006/api2/json/access/domains > /run/proxmox-lab-domains
perl -MJSON::PP -0777 -ne 'exit !(grep { $_->{realm} eq "pam" } @{decode_json($_)->{data}})' /run/proxmox-lab-domains
echo "PVE_LAB_BOOT $phase $kernel $(cat /proc/sys/kernel/random/boot_id)"
if [[ $phase == 3 ]]; then
    sync
    systemctl --no-block poweroff
else
    if [[ $phase == 1 ]]; then
        grub-editenv /boot/grub/grubenv set next_entry=project
    fi
    echo "$((phase + 1))" > /var/lib/proxmox-lab-phase
    sync
    systemctl --no-block reboot
fi
