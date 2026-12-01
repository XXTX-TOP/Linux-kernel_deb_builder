#!/usr/bin/env bash
set -euo pipefail
kernel=$1
rpm -qf "/boot/vmlinuz-$kernel" "/usr/src/linux-headers-$kernel/Makefile"
bash "$(dirname "$0")/rpm-verify.sh" "$kernel"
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
