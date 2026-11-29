#!/usr/bin/env bash
# Boot the kernel extracted from its Debian package and verify the guest identity.
set -euo pipefail
if [[ $# -lt 3 || $# -gt 4 ]]; then echo "Usage: $0 IMAGE_DEB RELEASE [KERNEL_TREE] LOG" >&2; exit 2; fi
scripts=$(cd "$(dirname "$0")" && pwd)
image=$(realpath "$1"); release=$2; log=$(realpath -m "${4:-$3}")
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
dpkg-deb --fsys-tarfile "$image" | tar -xOf - "./boot/vmlinuz-$release" > kernel
guest_cc=cc
memory=1024
case "$(dpkg-deb -f "$image" Architecture)" in
    amd64) qemu=(qemu-system-x86_64 -machine q35 -cpu max); console=ttyS0; machine=x86_64 ;;
    arm64)
        qemu=(qemu-system-aarch64 -machine virt -cpu cortex-a72); console=ttyAMA0; machine=aarch64
        if gzip -t kernel 2>/dev/null; then mv kernel kernel.gz; gzip -d kernel.gz; fi ;;
    riscv64)
        qemu=(qemu-system-riscv64 -machine virt -bios default); console=ttyS0; machine=riscv64
        guest_cc=riscv64-linux-gnu-gcc
        if gzip -t kernel 2>/dev/null; then mv kernel kernel.gz; gzip -d kernel.gz; fi ;;
    loong64)
        qemu=(qemu-system-loongarch64 -machine virt -cpu la464 -bios /usr/share/qemu-efi-loongarch64/QEMU_EFI.fd)
        console=ttyS0; machine=loongarch64; guest_cc=loongarch64-linux-gnu-gcc; memory=2048 ;;
    *) exit 2 ;;
esac
"$guest_cc" -Os -static -o init "$scripts/boot-init.c"
mkdir root root/dev
cp init root/
(cd root && fakeroot sh -ec 'mknod dev/console c 5 1; chmod 600 dev/console; find . | cpio -o -H newc --owner=0:0') | gzip -n > initramfs.gz
# A direct kernel/initramfs boot needs no NIC or network option ROM.
status=0
timeout --kill-after=5s 240s "${qemu[@]}" -accel tcg -m "$memory" -smp 2 -nographic -no-reboot -nic none \
    -kernel kernel -initrd initramfs.gz -append "console=$console rdinit=/init panic=-1" > "$log" 2>&1 || status=$?
marker="XXTX_BOOT_OK $release $machine"
if (( status == 0 )); then
    if tr -d '\r' < "$log" | grep -Fx -- "$marker"; then exit 0; fi
    echo "Guest did not report expected marker: $marker" >&2
    status=1
else
    echo "QEMU boot failed with status $status for $release ($machine)" >&2
fi
tail -n 40 "$log" >&2
exit "$status"
