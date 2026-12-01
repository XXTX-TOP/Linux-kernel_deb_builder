#!/usr/bin/env bash
# Build a disposable OS disk and let the vendor bootloader perform all three boots.
set -euo pipefail
kind=$1 bundle=$(realpath "$2") results=$(realpath -m "$3")
case $kind in nixos|bootc) ;; *) exit 2 ;; esac
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'sudo rm -rf -- "$work"' EXIT
mkdir -p "$results" "$work/disk"
bash "$here/../ecosystems/stage.sh" "$bundle" "$work/stage"
rel=$(jq -er .kernelrelease "$work/stage/input.json")
bash "$here/$kind.sh" "$work/stage" "$work/disk"
cp /usr/share/OVMF/OVMF_VARS_4M.fd "$work/vars.fd"
if [[ $kind == nixos ]]; then
    drives=(-drive "if=virtio,format=qcow2,file=$work/disk/system.qcow2")
else
    drives=(-drive "if=virtio,format=raw,file=$work/disk/system.raw"
        -drive "if=virtio,format=raw,readonly=on,file=$work/disk/source.ext4")
fi
accel=(-accel tcg -cpu max)
if [[ -c /dev/kvm ]]; then accel=(-accel kvm -cpu host); fi
timeout -k 20s 20m sudo qemu-system-x86_64 -machine q35 "${accel[@]}" -m 4096 -smp 2 \
    -display none -serial stdio -monitor none -nic none \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
    -drive "if=pflash,format=raw,file=$work/vars.fd" "${drives[@]}" | tee "$results/boot.log"
python3 "$here/verify.py" "$results/boot.log" "$rel" "$kind"
