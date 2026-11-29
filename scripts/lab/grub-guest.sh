#!/bin/bash
# PID 1 of the lab disk. These commands only run inside the test VM.
set -eu
export PATH=/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
exec </dev/console >/dev/console 2>&1
fail() { echo "XXTX_GRUB_FAILURE step=${step:-setup} line=$1"; sync; busybox poweroff -f; }
trap 'fail "$LINENO"' ERR
mountpoint -q /proc || mount -t proc proc /proc
mountpoint -q /sys || mount -t sysfs sys /sys
mountpoint -q /dev || mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /run
mountpoint -q /dev/pts || mount -t devpts devpts /dev/pts
mount -o remount,rw /
read -r old < /etc/grub-lab-baseline
read -r new < /etc/grub-lab-candidate
step=$(cat /var/lib/grub-lab-step)
release=$(uname -r)
boot_id=$(cat /proc/sys/kernel/random/boot_id)
echo "XXTX_GRUB_BOOT $step $release $boot_id"
next() {
    echo "$1" > /var/lib/grub-lab-step
    sync
    busybox reboot -f
    sleep infinity
}
case "$step" in
    1)
        # Establish real previously-booted evidence for the candidate.
        [[ "$release" == "$new" ]]
        xkernel record-boot
        next 2 ;;
    2)
        [[ "$release" == "$old" ]]
        xkernel record-boot
        xkernel status
        xkernel rollback "$new"
        printf 'rollback\n' | script -qec "xkernel rollback $new --apply" /dev/null
        grub-editenv /boot/grub/grubenv list | grep -Fx "next_entry=gnulinux-advanced-lab>gnulinux-$new-advanced-lab"
        echo "XXTX_GRUB_SELECTED $new"
        next 3 ;;
    3)
        [[ "$release" == "$new" ]]
        [[ -z $(grub-editenv /boot/grub/grubenv list | sed -n 's/^next_entry=//p') ]]
        next 4 ;;
    4)
        [[ "$release" == "$old" ]]
        [[ -z $(grub-editenv /boot/grub/grubenv list | sed -n 's/^next_entry=//p') ]]
        echo "XXTX_GRUB_DEFAULT $old"
        sync; busybox poweroff -f; sleep infinity ;;
    *) fail "$LINENO" ;;
esac
