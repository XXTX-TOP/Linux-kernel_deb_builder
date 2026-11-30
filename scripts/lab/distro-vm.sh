#!/usr/bin/env bash
# Boot the publisher's unmodified complete Live ISO through UEFI and a serial report probe.
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
distro=$1 mode=$2 out=$(realpath -m "$3")
bundle=$(realpath -m "${4:-bundle}")
mkdir -p "$out"
IFS=$'\t' read -r id edition family _major algorithm release_hash media source kernel initrd < <(
    awk -F '\t' -v id="$distro" '$1 == id {print}' "$scripts/distro-media.tsv")
[[ $id == "$distro" && $algorithm =~ ^(sha256|md5)$ && $mode =~ ^(vendor|project|installed)$ ]]
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
printf 'media=%s\nedition=%s\nofficial_source=%s\nofficial_%s=%s\n' \
    "$media" "$edition" "$source" "$algorithm" "$release_hash" > "$out/media.txt"
mirrors=("$media")
if [[ $family == deepin ]]; then
    suffix=${media#https://cdimage.deepin.com/releases/}
    mirrors+=("https://mirror.math.princeton.edu/pub/deepin-cd/$suffix" "https://ftp.fau.de/deepin-cd/$suffix")
else
    suffix=${media#https://cdimage.openkylin.top/}
    mirrors+=("https://mirror.accum.se/mirror/openkylin.top/releases/$suffix"
              "https://mirror.nju.edu.cn/openkylin-cdimage/$suffix")
    if [[ $id == openkylin-2 ]]; then mirrors+=("https://mirrors.dotsrc.org/openkylin-cdimage/$suffix"); fi
fi
aria2c --allow-overwrite=true --auto-file-renaming=false --file-allocation=none --max-tries=3 --uri-selector=adaptive \
    --retry-wait=5 --timeout=40 --connect-timeout=20 -j1 -s8 -x4 --summary-interval=45 -o media.iso "${mirrors[@]}"
printf '%s  media.iso\n' "$release_hash" | "${algorithm}sum" --check --strict
sha256sum media.iso >> "$out/media.txt"
if [[ $algorithm == md5 ]]; then
    # These independent observations supplement the publisher's MD5 integrity check.
    observed=$(awk -v id="$id" '$2 == id {print $1}' "$scripts/distro-observed.sha256")
    [[ $observed =~ ^[a-f0-9]{64}$ ]]
    printf '%s  media.iso\n' "$observed" | sha256sum -c --strict
fi
if [[ $mode == installed ]]; then
    [[ $id == deepin-25 || $id == openkylin-2 ]]
    bash "$scripts/installed-media.sh" "$family"
    if [[ $family == deepin ]]; then mv install.iso media.iso; fi
fi
mkdir -p extra/scripts/init-bottom extra/xxtx
xorriso -osirrox on -indev media.iso -extract "$initrd" vendor-initrd
unmkinitramfs vendor-initrd native-initrd
mapfile -t orders < <(find native-initrd -type f -path '*/scripts/init-bottom/ORDER')
if (( ${#orders[@]} == 1 )); then
    cp "${orders[0]}" extra/scripts/init-bottom/ORDER
    printf '\n/scripts/init-bottom/zz-xxtx-lab "$@"\n' >> extra/scripts/init-bottom/ORDER
elif (( ${#orders[@]} > 1 )); then
    echo "Ambiguous init-bottom ordering in the vendor initramfs" >&2; exit 1
fi
if [[ $mode == installed ]]; then
    cp "$scripts/installed-live-guest.sh" extra/xxtx/observe
    if [[ $family == openkylin ]]; then mv ky-installer.cfg extra/xxtx/ky-installer.cfg; fi
else
    cp "$scripts/distro-guest.sh" extra/xxtx/observe
fi
cat > extra/scripts/init-bottom/zz-xxtx-lab <<'HOOK'
#!/bin/sh
case "$1" in prereqs) exit 0;; esac
base=${rootmnt:-/root}
test -d "$base/etc" || exit 1
mkdir -p "$base/etc/xxtx-lab" "$base/etc/systemd/system/multi-user.target.wants"
if test -s /xxtx/ky-installer.cfg; then
    # Casper has already mounted the verified SquashFS. The installer reads its answer from /cdrom.
    answers="$base/etc/xxtx-lab/answers"
    lower="$base/etc/xxtx-lab/original-cdrom"
    test -s "$base/cdrom/casper/filesystem.squashfs" || exit 1
    mkdir -p "$answers" "$lower"
    cp /xxtx/ky-installer.cfg "$answers/"
    mount -o bind "$base/cdrom" "$lower" || exit 1
    mount -t overlay -o "ro,lowerdir=$answers:$lower" overlay "$base/cdrom" || exit 1
    cmp /xxtx/ky-installer.cfg "$base/cdrom/ky-installer.cfg" || exit 1
fi
if test -s /xxtx/runtime-modules.tar.gz; then
    release=$(cat /xxtx/project-release)
    mkdir -p "$base/lib/modules/$release"
    gzip -dc /xxtx/runtime-modules.tar.gz | tar -xf - -C "$base/lib/modules/$release" || exit 1
fi
cp /xxtx/observe "$base/etc/xxtx-lab/observe"
chmod 755 "$base/etc/xxtx-lab/observe"
cat > "$base/etc/systemd/system/xxtx-live-probe.service" <<'UNIT'
[Unit]
Description=Observe the distribution's real live userspace
After=basic.target
[Service]
Type=simple
ExecStart=/etc/xxtx-lab/observe
UNIT
ln -sf ../xxtx-live-probe.service "$base/etc/systemd/system/multi-user.target.wants/xxtx-live-probe.service"
HOOK
chmod +x extra/scripts/init-bottom/zz-xxtx-lab

if [[ $mode == project ]]; then
    release=$(jq -er .kernelrelease "$bundle/build-info.json")
    [[ $release =~ ^[0-9][A-Za-z0-9.+_-]+$ ]]
    dpkg-deb -x "$bundle"/linux-image-*.deb pkg
    if [[ -d pkg/usr/lib/modules && ! -e pkg/lib ]]; then ln -s usr/lib pkg/lib; fi
    depmod -b pkg "$release"
    tree="lib/modules/$release"
    srcroot=$(realpath "pkg/$tree")
    destination="extra/$tree"
    if find native-initrd -type d -path '*/usr/lib/modules' | grep -q .; then destination="extra/usr/$tree"; fi
    mkdir -p "$destination"
    cp "$srcroot"/modules.* "$destination/"
    for module in isofs squashfs erofs overlay loop ahci ata_piix sr_mod sd_mod virtio_blk virtio_pci \
            virtio_gpu bochs drm_kms_helper usbhid hid_generic evdev nls_utf8 udf ext4 fuse dm_mod; do
        modules=$(modprobe -d "$PWD/pkg" -S "$release" --show-depends "$module" 2>/dev/null) || continue
        while read -r action file _; do
            [[ $action == insmod ]] || continue
            path=$(realpath "$file")
            [[ $path == "$srcroot/"* ]]
            install -Dm644 "$path" "$destination/${path#"$srcroot/"}"
        done <<< "$modules"
    done
    # After pivot_root, udev and the desktop need the complete matching module
    # tree. The smaller set above is only for locating the live filesystem.
    tar -C "$srcroot" --exclude=./build --exclude=./source -cf - . | gzip -1n > extra/xxtx/runtime-modules.tar.gz
    printf '%s\n' "$release" > extra/xxtx/project-release
    cp "pkg/boot/vmlinuz-$release" selected-kernel
else
    xorriso -osirrox on -indev media.iso -extract "$kernel" selected-kernel
fi
(cd extra && find . -print0 | sort -z | cpio --null -o -H newc --owner=0:0) > extra.cpio
# The legacy LZ4 decoder treats bytes of a following compressed archive as
# another LZ4 block. Keep early microcode verbatim and place both CPIO archives
# into a single gzip stream which the distribution and project kernels support.
read -r prefix decoder < <(python3 "$scripts/initrd-stream.py" vendor-initrd)
head -c "$prefix" vendor-initrd > instrumented-initrd
{ tail -c "+$((prefix + 1))" vendor-initrd | "$decoder" -dc; cat extra.cpio; } |
    gzip -1n >> instrumented-initrd
if [[ $family == deepin ]]; then options='boot=live union=overlay locales=C.UTF-8'; else options='boot=casper locale=C.UTF-8 live ignore_uuid'; fi
if [[ $mode == installed ]]; then
    if [[ $family == deepin ]]; then options="boot=live union=overlay livecd-installer locales=zh_CN.UTF-8";
    else options="boot=casper only-ubiquity automatic-ubiquity automatic locale=zh_CN ignore_uuid"; fi
fi
cmdline="$options console=tty0 console=ttyS0,115200 systemd.mask=serial-getty@ttyS0.service panic=10"
printf '%s\n' "$cmdline" > "$out/cmdline.txt"
# Embed both initrds in the boot image. The firmware and stub only need to
# open the removable EFI executable; the live system itself locates the ISO.
# Kernel release identity is measured inside the guest after switching root.
ukify=/usr/lib/systemd/ukify
if [[ ! -x $ukify ]]; then ukify=$(command -v ukify); fi
"$ukify" build --linux selected-kernel --initrd instrumented-initrd \
    --cmdline "$cmdline" --output BOOTX64.EFI
"$ukify" inspect BOOTX64.EFI > "$out/uki-sections.txt"
size=$((32 + $(du -m BOOTX64.EFI | cut -f1)))
truncate -s "${size}M" esp.img
mkfs.vfat -F 32 esp.img >/dev/null
mmd -i esp.img ::/EFI ::/EFI/BOOT
mcopy -i esp.img BOOTX64.EFI ::/EFI/BOOT/BOOTX64.EFI
# A raw FAT volume alone is not an EFI System Partition. OVMF would
# fall through to the uninstrumented DVD without a bootable GPT ESP.
truncate -s "$((size + 2))M" probe-disk.raw
sgdisk -n "1:2048:$((2048 + size * 2048 - 1))" -t 1:ef00 -c 1:XXTX-PROBE probe-disk.raw
dd if=esp.img of=probe-disk.raw bs=1M seek=1 conv=notrunc,sparse status=none
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
accel=tcg cpu=max
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=kvm; cpu=host; fi
echo "QEMU accelerator: $accel" >> "$out/media.txt"
if [[ $mode == installed ]]; then
    bash "$scripts/installed-machine.sh" "$family" "$out" "$accel"
    exit
fi
status=0
timeout -k 10s 14m qemu-system-x86_64 -machine q35 -accel "$accel" -cpu "$cpu" -smp 2 -m 4096 \
    -display none -vga virtio -serial stdio -monitor none -no-reboot -nic none -boot strict=on \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive if=pflash,format=raw,file=vars.fd -drive if=none,id=probe,format=raw,file=probe-disk.raw \
    -device virtio-blk-pci,drive=probe,bootindex=1 -cdrom media.iso \
    > "$out/serial.log" 2>&1 &
qemu=$!
while kill -0 "$qemu" 2>/dev/null; do
    if grep -aq '^XXTX_LIVE_END ' "$out/serial.log"; then
        # Live shutdown may prompt the user to eject the optical medium. The
        # disposable VM can be stopped once all observations are on the host.
        kill "$qemu" 2>/dev/null || true
        break
    fi
    sleep 2
done
wait "$qemu" || status=$?
tr -d '\r' < "$out/serial.log" > "$out/boot.log"
if ! grep -aq '^XXTX_LIVE_END ' "$out/boot.log"; then
    tail -40 "$out/boot.log"
    if (( status != 0 )); then exit "$status"; else exit 1; fi
fi
