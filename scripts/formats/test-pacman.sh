#!/usr/bin/env bash
# Test the actual packages inside a disposable Arch Linux environment.
set -euo pipefail
dir=$1 name=$2 kernel=$3 expected=$4
[[ -e /.dockerenv && $(uname -m) == x86_64 ]]
packages=("$dir"/*.pkg.tar.zst)
[[ ${#packages[@]} == 2 ]]
for pkg in "${packages[@]}"; do
    [[ $(pacman -Qp "$pkg" | cut -d' ' -f2) == "$expected" ]]
    bsdtar -tf "$pkg" > /tmp/package-entries
    grep -Fxq .MTREE /tmp/package-entries
    grep -Fxq .BUILDINFO /tmp/package-entries
done
# This target has no real boot device. Use deterministic generic initramfs hooks.
mkdir -p /etc/mkinitcpio.conf.d
printf '%s\n' 'HOOKS=(base udev modconf block filesystems)' > /etc/mkinitcpio.conf.d/xxtx-container.conf
pacman -U --noconfirm "${packages[@]}"
[[ $(pacman -Q "$name") == "$name $expected" && $(pacman -Q "$name-headers") == "$name-headers $expected" ]]
pacman -Qk "$name" "$name-headers"
[[ $(pacman -Qqo "/usr/lib/modules/$kernel/vmlinuz") == "$name" ]]
[[ $(pacman -Qqo "/usr/lib/modules/$kernel/build") == "$name-headers" ]]
cmp "/boot/vmlinuz-$name" "/usr/lib/modules/$kernel/vmlinuz"
[[ -s "/boot/initramfs-$name.img" ]]
lsinitcpio "/boot/initramfs-$name.img" > /tmp/initramfs-contents
grep -Eq '^\.?/?init$' /tmp/initramfs-contents
mod=$(mktemp -d)
printf '%s\n' 'obj-m := xxtx_check.o' > "$mod/Kbuild"
printf '%s\n' '#include <linux/module.h>' 'MODULE_LICENSE("GPL");' > "$mod/xxtx_check.c"
make -C "/usr/lib/modules/$kernel/build" M="$mod" modules
[[ $(modinfo -F vermagic "$mod/xxtx_check.ko" | cut -d' ' -f1) == "$kernel" ]]
pacman -R --noconfirm "$name-headers" "$name"
[[ ! -e /boot/vmlinuz-$name && ! -e /boot/initramfs-$name.img && ! -e /usr/lib/modules/$kernel/build ]]
printf '%s\n' "$name $expected passed Arch package installation, mkinitcpio, external module and removal checks."
