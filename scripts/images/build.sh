#!/usr/bin/env bash
# Build a real Debian UEFI root disk from the validated project package; no host disks are opened.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
bundle=$(realpath "$1") kernel=$(realpath "$2") out=$(realpath -m "$3")
mkdir -p "$out"
(cd "$bundle" && sha256sum --strict -c SHA256SUMS)
release=$(jq -er .kernelrelease "$bundle/build-info.json")
arch=$(jq -er .arch "$bundle/build-info.json")
[[ "$release" =~ ^[0-9][A-Za-z0-9.+_-]+$ && "$arch" == "$(dpkg --print-architecture)" ]]
case "$arch" in
    amd64) loader=BOOTX64.EFI; console=ttyS0; machine=x86_64; board=q35; qemu='qemu-system-x86_64'
        fw=/usr/share/OVMF/OVMF_CODE_4M.fd; vars=/usr/share/OVMF/OVMF_VARS_4M.fd; cpu=max ;;
    arm64) loader=BOOTAA64.EFI; console=ttyAMA0; machine=aarch64; board=virt; qemu='qemu-system-aarch64'
        fw=/usr/share/AAVMF/AAVMF_CODE.fd; vars=/usr/share/AAVMF/AAVMF_VARS.fd; cpu=cortex-a72 ;;
    *) exit 2 ;;
esac
secure=${SECURE_BOOT:-false}
[[ $secure == true || $secure == false ]]
work=$(mktemp -d)
container='' pid=''
cleanup() {
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
    if [[ -n "$container" ]]; then docker rm "$container" >/dev/null; fi
    sudo rm -rf -- "$work"
}
trap cleanup EXIT
cd "$work"
mkdir context root
cp "$bundle"/linux-image-*.deb context/
cat > context/Dockerfile <<'GUEST'
FROM debian:trixie-slim
COPY *.deb /input/
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    systemd-sysv udev dbus linux-base kmod initramfs-tools busybox zstd cloud-init \
    openssh-server qemu-guest-agent ca-certificates /input/*.deb \
    && printf 'COMPRESS=gzip\n' >/etc/initramfs-tools/conf.d/xxtx \
    && for image in /boot/vmlinuz-*; do release=${image#/boot/vmlinuz-}; \
         if [ -s "/boot/initrd.img-$release" ]; then mode=-u; else mode=-c; fi; \
         update-initramfs "$mode" -k "$release" || exit 1; done \
    && rm -rf /var/lib/apt/lists/* /input /var/lib/cloud/* \
    && rm -f /etc/ssh/ssh_host_* && truncate -s 0 /etc/machine-id
GUEST
docker build --iidfile image.id context
container=$(docker create "$(cat image.id)")
docker export "$container" | sudo tar -xpf - -C root
sudo rm -f root/.dockerenv root/run/.containerenv root/run/systemd/container
sudo mkdir -p root/boot/efi
printf 'LABEL=xxtx-root / ext4 defaults 0 1\nLABEL=XXTXEFI /boot/efi vfat umask=0077,nofail 0 2\n' | sudo tee root/etc/fstab >/dev/null
# The verified incoming kernel may have had arm64 gzip framing; bench-fetch supplies the native EFI-stub image.
ukify=/usr/lib/systemd/ukify
if [[ ! -x $ukify ]]; then ukify=$(command -v ukify); fi
base="linux-$release"
sudo install -m 600 -o "$(id -u)" -g "$(id -g)" "root/boot/initrd.img-$release" initramfs
"$ukify" build --linux="$kernel" --initrd="$work/initramfs" \
    --cmdline="root=LABEL=xxtx-root rw console=$console,115200" --os-release="@$work/root/usr/lib/os-release" \
    --uname="$release" --output="$out/$base.efi"
if [[ $secure == true ]]; then
    # This identity belongs to this disposable firmware instance alone.
    (umask 077; openssl req -new -x509 -newkey rsa:3072 -nodes -sha256 -days 2 \
        -subj '/CN=XXTX ephemeral Secure Boot lab/' -keyout db.key -out db.pem)
    sbsign --key db.key --cert db.pem --output signed.efi "$out/$base.efi"
    sbverify --cert db.pem signed.efi
    if sbverify --cert db.pem "$out/$base.efi"; then exit 1; fi
    mv signed.efi "$out/$base.efi"
    cp db.pem "$out/test-certificate.pem"
fi
"$ukify" inspect "$out/$base.efi" > "$out/uki-sections.txt"
for section in .linux .initrd .cmdline .uname .osrel; do grep -Fq "$section" "$out/uki-sections.txt"; done
esp_mb=$((32 + $(du -m "$out/$base.efi" | cut -f1)))
(( esp_mb >= 64 )) || esp_mb=64
truncate -s "${esp_mb}M" esp.img
mkfs.vfat -F 32 -n XXTXEFI esp.img >/dev/null
mmd -i esp.img ::/EFI ::/EFI/BOOT
mcopy -i esp.img "$out/$base.efi" "::/EFI/BOOT/$loader"
mcopy -i esp.img "::/EFI/BOOT/$loader" from-esp.efi
cmp "$out/$base.efi" from-esp.efi
truncate -s 5G root.ext4
sudo mkfs.ext4 -q -F -L xxtx-root -d root root.ext4
esp_start=2048; root_start=$((esp_start + esp_mb*2048))
root_sectors=$((5 * 1024 * 1024 * 1024 / 512))
truncate -s "$(( (root_start + root_sectors + 2048) * 512 ))" disk.raw
sgdisk -n "1:$esp_start:$((root_start-1))" -t 1:ef00 -c 1:EFI \
    -n "2:$root_start:$((root_start+root_sectors-1))" -t 2:8300 -c 2:Linux disk.raw
dd if=esp.img of=disk.raw bs=1M seek=1 conv=notrunc,sparse status=none
dd if=root.ext4 of=disk.raw bs=1M seek=$((1+esp_mb)) conv=notrunc,sparse status=none
qemu-img convert -f raw -O qcow2 -c disk.raw "$out/$base.qcow2"
qemu-img check "$out/$base.qcow2"
qemu-img info --output=json "$out/$base.qcow2" > "$out/qcow2-info.json"
qemu-img create -f qcow2 -F qcow2 -b "$out/$base.qcow2" boot-overlay.qcow2
extra=()
if [[ $secure == true ]]; then
    owner=$(cat /proc/sys/kernel/random/uuid)
    virt-fw-vars -i "$vars" -o vars.fd --set-pk "$owner" db.pem --add-kek "$owner" db.pem \
        --add-db "$owner" db.pem --sb
    if [[ $arch == amd64 ]]; then
        fw=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd
        board=q35,smm=on
        extra=(-global 'driver=cfi.pflash01,property=secure,value=on')
    else
        fw=/usr/share/AAVMF/AAVMF_CODE.secboot.fd
    fi
else
    cp "$vars" vars.fd
fi
accel=tcg
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=kvm; cpu=host; fi
"$qemu" -machine "$board" "${extra[@]}" -accel "$accel" -cpu "$cpu" -m 2048 -smp 2 -display none \
    -nic none -monitor none -no-reboot -serial file:"$out/boot.log" \
    -drive if=pflash,format=raw,readonly=on,file="$fw" -drive if=pflash,format=raw,file=vars.fd \
    -drive if=virtio,format=qcow2,file=boot-overlay.qcow2 -device virtio-serial-pci \
    -chardev socket,path="$work/guest.sock",server=on,wait=off,id=guest \
    -device virtserialport,chardev=guest,name=org.qemu.guest_agent.0 &
pid=$!
python3 "$repo/scripts/images/boot-probe.py" "$work/guest.sock" "$release" "$machine" "$out/guest.json" --secure-boot "$secure"
cp "$bundle/build-info.json" "$out/input.json"
files=("$base.efi" "$base.qcow2")
if [[ $secure == true ]]; then files+=(test-certificate.pem); fi
(cd "$out" && sha256sum "${files[@]}" > SHA256SUMS)
