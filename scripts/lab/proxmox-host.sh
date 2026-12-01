#!/usr/bin/env bash
# Install on a disposable filesystem and boot it through the normal systemd entry point.
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
bundle=$(realpath "$1")
mkdir -p "$2"
output=$(realpath "$2")
project=$(jq -er .kernelrelease "$bundle/build-info.json")
[[ $project =~ ^[0-9][A-Za-z0-9.+_-]+$ ]]
(cd "$bundle" && sha256sum --strict -c SHA256SUMS)
work=$(mktemp -d)
container=''
cleanup() {
    if [[ -n $container ]]; then docker rm "$container" >/dev/null; fi
    sudo rm -rf -- "$work"
}
trap cleanup EXIT
cd "$work"
mkdir root
curl --retry 4 --proto '=https' --proto-redir '=https' -fsSLo archive-key https://enterprise.proxmox.com/debian/proxmox-archive-keyring-trixie.gpg
echo '136673be77aba35dcce385b28737689ad64fd785a797e57897589aed08db6e45  archive-key' | sha256sum -c -
image=debian:trixie-slim@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d
container=$(docker create --hostname pvelab --add-host pvelab.example.test:10.0.2.15 \
    -v "$PWD/archive-key:/archive-key:ro" -v "$bundle:/input:ro" -v "$scripts/proxmox:/checks:ro" \
    -e "PROJECT_KERNEL=$project" "$image" bash /checks/install.sh)
docker start -a "$container" 2>&1 | tee "$output/install.log"
[[ $(docker inspect -f '{{.State.ExitCode}}' "$container") == 0 ]]
docker export "$container" | sudo tar -xpf - -C root
docker rm "$container" >/dev/null
container=''
sudo rm -f root/.dockerenv root/run/.containerenv root/run/systemd/container
vendor=$(sudo cat root/etc/proxmox-lab-vendor)
[[ $vendor == *-pve && $vendor != "$project" ]]
sudo cat root/etc/proxmox-lab-packages | tee "$output/packages.txt"
uuid=$(cat /proc/sys/kernel/random/uuid)
printf '%s\n' "${uuid//-/}" | sudo tee root/etc/machine-id >/dev/null
printf 'UUID=%s / ext4 defaults 0 1\n' "$uuid" | sudo tee root/etc/fstab >/dev/null
echo pvelab | sudo tee root/etc/hostname >/dev/null
printf '127.0.0.1 localhost\n10.0.2.15 pvelab.example.test pvelab\n::1 localhost\n' | sudo tee root/etc/hosts >/dev/null
sudo tee root/etc/network/interfaces >/dev/null <<'NETWORK'
auto lo
iface lo inet loopback
auto eth0
iface eth0 inet static
    address 10.0.2.15/24
NETWORK
echo "$project" | sudo tee root/etc/proxmox-lab-project >/dev/null
echo 1 | sudo tee root/var/lib/proxmox-lab-phase >/dev/null
mkdir -p iso/boot/grub
sudo mkdir -p root/boot/grub
sudo cp -a /usr/lib/grub/i386-pc root/boot/grub/
# GRUB expands the root variable during guest startup.
# shellcheck disable=SC2016
printf 'search --fs-uuid --set=root %s\nset prefix=($root)/boot/grub\nconfigfile /boot/grub/grub.cfg\n' "$uuid" > iso/boot/grub/grub.cfg
cat > grub.cfg <<'GRUB'
set timeout=0
set default=vendor
load_env
if [ -n "${next_entry}" ]; then
    set default="${next_entry}"
    set next_entry=
    save_env next_entry
fi
GRUB
for id in vendor project; do
    release=${!id}
    printf "menuentry '%s' --id '%s' {\n" "$release" "$id"
    printf ' linux /boot/vmlinuz-%s root=/dev/vda rw console=ttyS0 net.ifnames=0 panic=-1\n' "$release"
    printf ' initrd /boot/initrd.img-%s\n}\n' "$release"
done >> grub.cfg
grub-script-check grub.cfg
sudo cp grub.cfg root/boot/grub/
sudo grub-editenv root/boot/grub/grubenv create
truncate -s 14G guest.ext4
sudo mkfs.ext4 -q -F -U "$uuid" -d root guest.ext4
grub-mkrescue -o boot.iso iso
accel=(-accel "tcg,thread=multi" -cpu max)
if [[ -c /dev/kvm ]]; then
    sudo setfacl -m "u:$(id -u):rw" /dev/kvm
    accel=(-accel kvm -cpu host)
fi
date +%s > started
rc=0
timeout --kill-after=10s 1800s qemu-system-x86_64 "${accel[@]}" -machine q35 -smp 2 -m 3072 \
    -display none -monitor none -serial stdio -nic user,model=virtio-net-pci -boot order=d -cdrom boot.iso \
    -drive file=guest.ext4,format=raw,if=virtio > "$output/serial.log" 2>&1 || rc=$?
tr -d '\r' < "$output/serial.log" > "$output/boot.log"
tail -60 "$output/boot.log"
(( rc == 0 ))
awk '/^PVE_LAB_BOOT / {print $2,$3}' "$output/boot.log" > actual
printf '1 %s\n2 %s\n3 %s\n' "$vendor" "$project" "$vendor" | diff -u - actual
[[ $(awk '/^PVE_LAB_BOOT / {print $4}' "$output/boot.log" | sort -u | wc -l) -eq 3 ]]
jq -n --arg vendor "$vendor" --arg project "$project" --arg release "$(jq -er .benchmark_input.ref "$bundle/build-info.json")" \
    --argjson boot_seconds "$(( $(date +%s) - $(<started) ))" \
    '{vendor:$vendor, project:$project, source:$release, boot_seconds:$boot_seconds, boots:["vendor","project","vendor"], services:["pve-cluster","pvedaemon","pveproxy"], tests:["pmxcfs","node-status","https-pam-realm"]}' > "$output/result.json"
