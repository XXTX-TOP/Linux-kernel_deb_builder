#!/usr/bin/env bash
# Boot the kernel extracted from its Debian package and verify the guest identity.
set -euo pipefail
image=$(realpath "$1"); release=$2; log=$(realpath -m "${4:-$3}")
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
dpkg-deb --fsys-tarfile "$image" | tar -xOf - "./boot/vmlinuz-$release" > kernel
case "$(dpkg-deb -f "$image" Architecture)" in
    amd64) qemu=(qemu-system-x86_64 -machine q35 -cpu max); console=ttyS0; machine=x86_64 ;;
    arm64)
        qemu=(qemu-system-aarch64 -machine virt -cpu cortex-a72); console=ttyAMA0; machine=aarch64
        if gzip -t kernel 2>/dev/null; then mv kernel kernel.gz; gzip -d kernel.gz; fi ;;
    *) exit 2 ;;
esac
cat > init.c <<'C'
#include <stdio.h>
#include <sys/reboot.h>
#include <sys/utsname.h>
#include <unistd.h>
int main(void) {
    struct utsname u;
    if (uname(&u) == 0) {
        printf("XXTX_BOOT_OK %s %s\n", u.release, u.machine);
        fflush(stdout);
    }
    reboot(RB_POWER_OFF);
    for (;;) pause();
}
C
cc -Os -static -o init init.c
mkdir root root/dev
cp init root/
(cd root && fakeroot sh -ec 'mknod dev/console c 5 1; chmod 600 dev/console; find . | cpio -o -H newc --owner=0:0') | gzip -n > initramfs.gz
timeout 240 "${qemu[@]}" -accel tcg -m 1024 -smp 2 -nographic -no-reboot \
    -kernel kernel -initrd initramfs.gz -append "console=$console rdinit=/init panic=-1" > "$log" 2>&1
tr -d '\r' < "$log" | grep -Fx "XXTX_BOOT_OK $release $machine"
