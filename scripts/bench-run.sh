#!/usr/bin/env bash
# BASELINE and CANDIDATE are verified, extracted release directories.
set -euo pipefail
arch=$1 baseline=$(realpath "$2") candidate=$(realpath "$3") out=$4
scripts=$(cd "$(dirname "$0")" && pwd)
[[ $(dpkg --print-architecture) == "$arch" ]]
case "$arch" in
    amd64) qemu='qemu-system-x86_64'; machine=q35; cpu=max; console=ttyS0; uname_arch=x86_64 ;;
    arm64) qemu='qemu-system-aarch64'; machine=virt; cpu='cortex-a72'; console=ttyAMA0; uname_arch=aarch64 ;;
    *) exit 2 ;;
esac
if cmp -s "$baseline/kernel" "$candidate/kernel"; then
    echo "Both inputs contain the same kernel image for $arch; select two distinct builds." >&2
    exit 2
fi
mkdir "$out"
cd "$out"
pair_args=(pair)
if [[ ${5:-} == release-revisions ]]; then pair_args+=(--release-revisions); fi
python3 "$scripts/bench-input.py" "${pair_args[@]}" "$baseline/input.json" "$candidate/input.json" > provenance.md
mkdir -p root/dev
cc -O2 -static -Wall -Wextra -Werror "$scripts/bench-init.c" -o root/init
(cd root && fakeroot sh -ec '
    mknod dev/console c 5 1
    printf "%s\n" dev dev/console init | cpio -o -H newc --owner=0:0
') | gzip -n > initramfs.gz
# Fixed for both images. No network, guest disk or hardware acceleration.
args=(-machine "$machine" -cpu "$cpu" -accel tcg -m 1024 -smp 1 -nographic
      -no-reboot -nic none -monitor none -initrd initramfs.gz
      -append "console=$console rdinit=/init panic=-1 quiet nokaslr")
{
    uname -a
    lscpu
    "$qemu" --version
    cc --version
    printf 'Command: %q ' "$qemu"
    printf '%q ' "${args[@]}"
    printf '\n'
    sha256sum initramfs.gz "$baseline/kernel" "$candidate/kernel"
} > environment.txt
for name in baseline candidate; do
    cp "${!name}/input.json" "$name.json"
done
printf 'sample,order,variant,release,boot_ns,getpid_ns,pipe_ns\n' > samples.csv
for round in 0 1 2 3 4 5; do
    if (( round % 2 )); then pair=(candidate baseline); else pair=(baseline candidate); fi
    order=0
    for variant in "${pair[@]}"; do
        order=$((order + 1))
        dir=${!variant}
        release=$(jq -er .kernelrelease "$dir/input.json")
        log="round-$round-$variant.log"
        timeout --kill-after=5s 240s "$qemu" "${args[@]}" -kernel "$dir/kernel" > "$log" 2>&1 || {
            status=$?
            echo "QEMU benchmark failed for $variant ($release), exit $status" >&2
            tail -40 "$log" >&2
            exit "$status"
        }
        marker=$(tr -d '\r' < "$log" | grep '^XXTX_BENCH ') || {
            echo "Missing benchmark result for $variant ($release)" >&2
            tail -40 "$log" >&2
            exit 1
        }
        [[ "$marker" != *$'\n'* ]]
        read -r _ actual actual_arch boot getpid pipe extra <<< "$marker"
        [[ "$release" == "$actual" && "$actual_arch" == "$uname_arch" && -z "$extra" ]]
        for duration in "$boot" "$getpid" "$pipe"; do [[ "$duration" =~ ^[1-9][0-9]*$ ]]; done
        printf '%s,%s,%s,%s,%s,%s,%s\n' "$round" "$order" "$variant" "$release" "$boot" "$getpid" "$pipe" >> samples.csv
    done
done
cat provenance.md > comparison.md
printf '\n' >> comparison.md
python3 "$scripts/bench-report.py" samples.csv >> comparison.md
cat comparison.md
