#!/usr/bin/env bash
set -euo pipefail
family=$1 out=$2 accel=$3 cpu=$4
scripts=$(cd "$(dirname "$0")" && pwd)
qemu-img create -q -f qcow2 install-target.qcow2 160G
vm=(qemu-system-x86_64 -machine q35 -smp 4 -m 6000
    -display none -vga virtio -serial stdio -monitor none -no-reboot -nic none -boot strict=on
    -drive "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd"
    -drive "if=pflash,format=raw,file=vars.fd")
target=(-drive "if=none,id=target,format=qcow2,file=install-target.qcow2"
        -device "virtio-blk-pci,drive=target,serial=XXTX-INSTALL-TARGET,bootindex=2")
select_accelerator() {
    local stage=$1
    # The guestfs appliance can recreate /dev/kvm after the initial workflow ACL was granted.
    if [[ $accel == kvm && ${GITHUB_ACTIONS:-} == true && -c /dev/kvm ]]; then
        sudo setfacl -m "u:$(id -u):rw" /dev/kvm
    fi
    if [[ $accel == kvm ]] && python3 - <<'PY'
import fcntl
import os
with open('/dev/kvm','rb+') as kvm:
    os.close(fcntl.ioctl(kvm, 0xae01, 0))  # KVM_CREATE_VM
PY
    then
        acceleration=(-accel kvm -cpu "$cpu")
        echo "$stage accelerator=kvm" >> "$out/media.txt"
    else
        acceleration=(-accel tcg -cpu max)
        echo "$stage accelerator=tcg" >> "$out/media.txt"
    fi
}
select_accelerator installer
status=0
timeout -k 15s 24m "${vm[@]}" "${acceleration[@]}" -drive if=none,id=probe,format=raw,readonly=on,file=probe-disk.raw \
    -device virtio-blk-pci,drive=probe,serial=XXTX-INSTALL-BOOT,bootindex=1 "${target[@]}" -cdrom media.iso \
    > "$out/installer-serial.log" 2>&1 || status=$?
tr -d '\r' < "$out/installer-serial.log" | tail -130 > "$out/installer-tail.log"
echo "installer_qemu_exit=$status" >> "$out/media.txt"
mkdir -p marker/DEBIAN marker/usr/share/xxtx-atomic-proof
cat > marker/DEBIAN/control <<'CONTROL'
Package: xxtx-atomic-proof
Version: 1.0
Architecture: all
Maintainer: XXTX Kernel Lab <lab@example.invalid>
Description: Disposable offline kernel-lab deployment marker
CONTROL
echo XXTX-OFFLINE-UPDATE > marker/usr/share/xxtx-atomic-proof/revision
dpkg-deb --build --root-owner-group marker xxtx-lab-marker.deb
# Never attach host devices. This appliance sees only the newly created file.
LIBGUESTFS_BACKEND=direct /usr/bin/python3 "$scripts/installed-disk.py" install-target.qcow2 "$out" "$family" base
for stage in base updated rollback; do
    if [[ $stage != base ]]; then
        LIBGUESTFS_BACKEND=direct /usr/bin/python3 "$scripts/installed-disk.py" install-target.qcow2 "$out" "$family" "$stage"
    fi
    select_accelerator "$stage"
    timeout -k 15s 9m "${vm[@]}" "${acceleration[@]}" "${target[@]}" > "$out/$stage-serial.log" 2>&1 || true
    tr -d '\r' < "$out/$stage-serial.log" > "$out/$stage.log"
    grep -a "^XXTX_INSTALLED $stage " "$out/$stage.log"
    grep -a "^XXTX_PHASE_DONE $stage " "$out/$stage.log"
done
