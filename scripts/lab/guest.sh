#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
bundle=$(realpath "$1") out=$(realpath -m "$2")
info="$bundle/build-info.json"
release=$(jq -er .kernelrelease "$info"); version=$(jq -er .version "$info"); source=$(jq -er .source "$info")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$out" "$work/source/linux" "$work/root"/{bin,tools,proc,sys,dev,tmp}
cd "$work"
bash "$repo/scripts/verified-source.sh" "$version" "$source" "$work/source"
[[ $(<source/upstream.fingerprint) == "$(jq -er .upstream_signer "$info")" ]]
ksft=source/linux/tools/testing/selftests
cc -O2 -static -I"$ksft" -I"$ksft/timers" "$ksft/timers/nanosleep.c" -o root/tools/nanosleep -lrt -pthread
cp /bin/busybox root/bin/busybox
cp "$repo/scripts/lab/guest-init.sh" root/init
chmod 755 root/init
printf '%s\n' "$LEVEL" > root/level
disk=()
images=("$bundle"/linux-image-*.deb)
[[ ${#images[@]} == 1 && $(dpkg-deb -f "${images[0]}" Architecture) == "$ARCH" ]]
if [[ "$LEVEL" == L4 ]]; then
    cc -static -O2 -Wall -Wextra -Werror "$repo/scripts/lab/guest-api.c" -o root/tools/api
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 \
        https://github.com/linux-test-project/ltp/releases/download/20260930/ltp-full-20260930.tar.xz -o ltp.tar.xz
    printf '%s  ltp.tar.xz\n' b9837481134fa6eabce91c2fba57d96695f81360468f83e11e6982584ad4d29d | sha256sum -c -
    mkdir ltp
    tar -xJf ltp.tar.xz -C ltp --strip-components=1
    (cd ltp && ./configure && make -j2 -C testcases/kernel/syscalls/getpid)
    copy="$repo/scripts/lab/copy-binary.py"
    python3 "$copy" root ltp/testcases/kernel/syscalls/getpid/getpid01 getpid01
    for tool in stress-ng sysbench memtester hackbench cyclictest fio iperf3; do
        python3 "$copy" root "$(command -v "$tool")" "$tool"
    done
    # sysbench distributions may implement commands as Lua modules.
    if [[ -d /usr/share/sysbench ]]; then mkdir -p root/usr/share; cp -a /usr/share/sysbench root/usr/share/; fi
    bash "$repo/scripts/lab/stage-benchmarks.sh" root "$out"
    bash "$repo/scripts/lab/stage-modules.sh" root "${images[0]}" "$release"
    cp "$repo/scripts/lab/guest-deep.sh" root/guest-deep.sh
    cp "$bundle/kernel.config" root/kernel.config
    for fs in ext4 btrfs xfs ntfs lvm raid1 raid2; do
        size=128M
        if [[ "$fs" == xfs ]]; then size=400M; fi
        truncate -s "$size" "scratch.$fs"
        case "$fs" in
            ext4) mkfs.ext4 -q -F "scratch.$fs" ;;
            btrfs) mkfs.btrfs -q -f "scratch.$fs" ;;
            xfs) mkfs.xfs -q -f "scratch.$fs" ;;
            ntfs) mkntfs -q -F -Q "scratch.$fs" ;;
        esac
    done
fi
(
    cd root
    fakeroot sh -ec 'mknod dev/console c 5 1; chmod 600 dev/console; find . | cpio -o -H newc --owner=0:0'
) | gzip -1n > initramfs.gz
dpkg-deb --fsys-tarfile "${images[0]}" | tar -xOf - "./boot/vmlinuz-$release" > kernel
case "$ARCH" in
    amd64) qemu='qemu-system-x86_64'; cpu=max; machine=q35; console=ttyS0; block=virtio-blk-pci ;;
    arm64)
        qemu='qemu-system-aarch64'; cpu=cortex-a72; machine=virt; console=ttyAMA0; block=virtio-blk-device
        if gzip -t kernel 2>/dev/null; then mv kernel kernel.gz; gzip -d kernel.gz; fi ;;
    *) exit 2 ;;
esac
if [[ "$LEVEL" == L4 ]]; then
    for fs in ext4 btrfs xfs ntfs lvm raid1 raid2; do
        disk+=(-drive "if=none,file=$work/scratch.$fs,format=raw,id=$fs" -device "$block,drive=$fs,serial=lab-$fs")
    done
fi
"$qemu" --version > "$out/qemu-version.txt"
ram_mib=768
if [[ "$LEVEL" == L4 ]]; then
    # Generic amd64 modules and the L4 userspace exceed a 768 MiB guest's rootfs limit.
    ram_mib=2048
fi
printf '%s\n' "$ram_mib" > "$out/guest-memory-mib.txt"
sha256sum kernel initramfs.gz > "$out/guest-sha256.txt"
cp "$bundle/kernel.config" "$out/kernel.config"
timeout --kill-after=5s 780s "$qemu" -machine "$machine" -cpu "$cpu" -accel tcg -smp 2 -m "$ram_mib" \
    -nographic -no-reboot -nic none -monitor none -kernel kernel -initrd initramfs.gz "${disk[@]}" \
    -append "console=$console rdinit=/init panic=-1 quiet" > "$out/guest.log" 2>&1 || {
        status=$?; tail -45 "$out/guest.log" >&2; exit "$status";
    }
