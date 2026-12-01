#!/usr/bin/env bash
# Prepare kernel, initramfs and matching modules in an offline OSTree deployment.
set -euo pipefail
repo=$1 commit=$2 release=$3 payload=$4
[[ $(systemd-detect-virt) =~ ^(kvm|qemu)$ && -b /dev/disk/by-id/virtio-XXTX-INSTALL-TARGET ]]
[[ $commit =~ ^[0-9a-f]{64}$ && $release =~ ^[0-9][A-Za-z0-9.+-]+$ ]]
stage=$(mktemp -d "$(dirname "$repo")/xxtx-checkout.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
ostree --repo="$repo" checkout "$commit" "$stage/tree"
root="$stage/tree"
dpkg-deb -x /etc/xxtx-lab/image.deb "$stage/image"
modules=$(find "$stage/image" -type d -path "*/lib/modules/$release" -print -quit)
[[ -n $modules && -s "$stage/image/boot/vmlinuz-$release" ]]
cp -a "$modules" "$root/usr/lib/modules/"
cp -a "$payload/usr/share/xxtx-atomic-proof" "$root/usr/share/"
# Only the private mount namespace sees these files. Use the vendor's initramfs hooks.
unshare --mount --propagation private bash -eu -c '
    mount -t tmpfs tmpfs /lib/modules
    mkdir "/lib/modules/$1"
    mount --bind "$2" "/lib/modules/$1"
    depmod "$1"
    mkinitramfs -o "$3" "$1"
' bash "$release" "$root/usr/lib/modules/$release" "$stage/initramfs"
# An OSTree commit advertises exactly one bootable kernel. The old commit stays intact.
for dir in "$root/boot" "$root/usr/lib/ostree-boot"; do
    [[ ! -d $dir ]] || find "$dir" -maxdepth 1 -type f \( -name 'vmlinuz-*' -o -name 'initramfs-*' -o -name 'initrd.img-*' \) -delete
done
find "$root/usr/lib/modules" -mindepth 2 -maxdepth 2 \( -name vmlinuz -o -name initramfs.img \) -delete
install -m644 "$stage/image/boot/vmlinuz-$release" "$root/usr/lib/modules/$release/vmlinuz"
install -m644 "$stage/initramfs" "$root/usr/lib/modules/$release/initramfs.img"
ostree --repo="$repo" commit --parent="$commit" --branch=xxtx-lab-offline --subject="Project kernel $release" --tree="dir=$root"
