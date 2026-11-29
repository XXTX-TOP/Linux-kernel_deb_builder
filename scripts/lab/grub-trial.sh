#!/usr/bin/env bash
# Construct a disposable BIOS GRUB CD and ext4 guest disk. Never use host block devices.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
baseline=$(realpath "$1") candidate=$(realpath "$2")
output=$(realpath -m "$3")
mkdir -p "$output"
old=$(jq -er .kernelrelease "$baseline/build-info.json")
new=$(jq -er .kernelrelease "$candidate/build-info.json")
[[ "$old" != "$new" && "$old" =~ ^[0-9][A-Za-z0-9.+_-]+$ && "$new" =~ ^[0-9][A-Za-z0-9.+_-]+$ ]]
work=$(mktemp -d)
container=''
cleanup() {
    if [[ -n $container ]]; then docker rm "$container" >/dev/null; fi
    sudo rm -rf -- "$work"
}
trap cleanup EXIT
cd "$work"
mkdir context root iso
for dir in "$baseline" "$candidate"; do
    (cd "$dir" && sha256sum --strict -c SHA256SUMS)
    cp "$dir"/linux-image-*.deb context/
done
cp "$repo/packaging/xkernel/xkernel" context/
cp "$repo/scripts/lab/grub-guest.sh" context/
cat > context/Dockerfile <<'GUEST'
FROM debian:trixie-slim
COPY *.deb /input/
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3-apt systemd grub2-common busybox util-linux initramfs-tools zstd kmod /input/*.deb \
    && printf 'COMPRESS=gzip\n' > /etc/initramfs-tools/conf.d/lab-compression \
    && for kernel in /boot/vmlinuz-*; do release=${kernel#/boot/vmlinuz-}; \
         if [ -s "/boot/initrd.img-$release" ]; then mode=-u; else mode=-c; fi; \
         update-initramfs "$mode" -k "$release" || exit 1; done \
    && rm -rf /var/lib/apt/lists/* /input
COPY --chmod=755 xkernel /usr/local/bin/xkernel
COPY --chmod=755 grub-guest.sh /sbin/grub-lab-init
GUEST
docker build --iidfile image.id context
container=$(docker create "$(cat image.id)")
docker export "$container" | sudo tar -xpf - -C root
sudo rm -f root/.dockerenv root/run/.containerenv root/run/systemd/container
sudo mkdir -p root/boot/grub
mkdir -p iso/boot/grub
sudo cp -a /usr/lib/grub/i386-pc root/boot/grub/
printf '%s\n' "$old" | sudo tee root/etc/grub-lab-baseline >/dev/null
printf '%s\n' "$new" | sudo tee root/etc/grub-lab-candidate >/dev/null
echo 1 | sudo tee root/var/lib/grub-lab-step >/dev/null
uuid=$(cat /proc/sys/kernel/random/uuid)
printf '%s\n' "${uuid//-/}" | sudo tee root/etc/machine-id >/dev/null
printf 'UUID=%s / ext4 defaults 0 1\n' "$uuid" | sudo tee root/etc/fstab >/dev/null
for release in "$old" "$new"; do sudo test -s "root/boot/initrd.img-$release"; done
cat > iso/boot/grub/grub.cfg <<CFG
search --fs-uuid --set=root $uuid
set prefix=(\$root)/boot/grub
configfile /boot/grub/grub.cfg
CFG
cat > grub.cfg <<'GRUB'
set timeout=0
set default=0
load_env
if [ -n "${next_entry}" ]; then
  set default="${next_entry}"
  set next_entry=
  save_env next_entry
fi
GRUB
entry() {
    printf "menuentry '%s' --id '%s' {\n" "$1" "$2"
    printf ' linux /boot/vmlinuz-%s root=/dev/vda rw init=/sbin/grub-lab-init console=ttyS0 panic=-1\n' "$1"
    printf ' initrd /boot/initrd.img-%s\n}\n' "$1"
}
entry "$old" default-old >> grub.cfg
echo "submenu 'Advanced kernels' --id 'gnulinux-advanced-lab' {" >> grub.cfg
for release in "$old" "$new"; do entry "$release" "gnulinux-$release-advanced-lab" >> grub.cfg; done
echo '}' >> grub.cfg
grub-script-check grub.cfg
sudo cp grub.cfg root/boot/grub/
sudo grub-editenv root/boot/grub/grubenv create
sudo grub-editenv root/boot/grub/grubenv set "next_entry=gnulinux-advanced-lab>gnulinux-$new-advanced-lab"
truncate -s 3G guest.ext4
sudo mkfs.ext4 -q -F -U "$uuid" -d root guest.ext4
grub-mkrescue -o boot.iso iso
# Ensure guest boot-time evidence postdates all files copied into the disk.
sleep 2
timeout --kill-after=5s 600s qemu-system-x86_64 -accel tcg -machine q35 -cpu max -m 1536 -smp 2 \
  -display none -monitor none -serial stdio -nic none -boot order=d -cdrom boot.iso \
  -drive file=guest.ext4,format=raw,if=virtio > "$output/serial.log" 2>&1 || {
    tail -70 "$output/serial.log" >&2; exit 1
}
tr -d '\r' < "$output/serial.log" > "$output/boot.log"
awk '/^XXTX_GRUB_BOOT / {print $2,$3}' "$output/boot.log" > actual
printf '1 %s\n2 %s\n3 %s\n4 %s\n' "$new" "$old" "$new" "$old" | diff -u - actual
[[ $(awk '/^XXTX_GRUB_BOOT / {print $4}' "$output/boot.log" | sort -u | wc -l) -eq 4 ]]
grep -Fx "XXTX_GRUB_SELECTED $new" "$output/boot.log"
grep -Fx "XXTX_GRUB_DEFAULT $old" "$output/boot.log"
