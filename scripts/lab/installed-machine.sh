#!/usr/bin/env bash
set -euo pipefail
family=$1 out=$2 accel=$3
scripts=$(cd "$(dirname "$0")" && pwd)
qemu-img create -q -f qcow2 install-target.qcow2 160G
vm=(-machine q35 -smp 4 -m 6000
    -display none -vga virtio -serial stdio -monitor none -no-reboot -nic none -boot strict=on
    -drive "if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd"
    -drive "if=pflash,format=raw,file=vars.fd")
target=(-drive "if=none,id=target,format=qcow2,file=install-target.qcow2"
        -device "virtio-blk-pci,drive=target,serial=XXTX-INSTALL-TARGET,bootindex=2")
status=0
bash "$scripts/installed-qemu.sh" installer 24m "$accel" "$out" "${vm[@]}" \
    -drive if=none,id=probe,format=raw,readonly=on,file=probe-disk.raw \
    -device virtio-blk-pci,drive=probe,serial=XXTX-INSTALL-BOOT,bootindex=1 "${target[@]}" -cdrom media.iso || status=$?
tr -d '\r' < "$out/installer-serial.log" | tail -130 > "$out/installer-tail.log"
echo "installer_qemu_exit=$status" >> "$out/media.txt"
if grep -aFxq XXTX_INSTALLER_FAILED "$out/installer-tail.log"; then
    echo 'The vendor installer reported a failure. See installer-tail.log.' >&2
    exit 1
fi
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
    # The login manager owns ttyS0. Give the observer a separate UART for unbroken records.
    bash "$scripts/installed-qemu.sh" "$stage" 15m "$accel" "$out" "${vm[@]}" "${target[@]}" \
        -serial "file:$out/$stage-observer.log" || true
    tr -d '\r' < "$out/$stage-observer.log" > "$out/$stage.log"
    grep -a "^XXTX_INSTALLED $stage " "$out/$stage.log"
    grep -a "^XXTX_PHASE_DONE $stage " "$out/$stage.log"
done
