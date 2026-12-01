"""Perform a configuration-preserving sysupgrade only inside a disposable QEMU disk."""
import argparse
import gzip
import json
import re
import runpy
import secrets
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from build import ROOT, asset, digest, metadata, run
from full_abi import versions
from upgrade_diagnostics import collect as collect_failure

serial = runpy.run_path(str(ROOT/'network-console.py'))['run']


def userspace_ready(log, offset):
    if not log.exists():
        return False
    with log.open('rb') as stream:
        stream.seek(offset)
        return b'Please press Enter to activate this console' in stream.read()


def ready(sock, process, log, offset=0, previous=None):
    deadline = time.monotonic()+240
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError('QEMU stopped before OpenWrt became ready')
        # Any serial input can interrupt GRUB or UEFI and prevent automatic boot.
        if not userspace_ready(log, offset):
            time.sleep(1)
            continue
        try:
            rc, text = serial(sock, 'test -s /etc/openwrt_release && cat /proc/sys/kernel/random/boot_id', 5)
            val=text.strip()
            if rc == 0 and re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', val) and val != previous:
                return val
        except (OSError, RuntimeError, TimeoutError):
            pass
        time.sleep(2)
    raise RuntimeError('OpenWrt did not boot with a new boot ID')


def retained_identity(output, version, target, kernel, nonce):
    # Kernel messages can arrive on this console while the shell prints its result.
    return output.splitlines().count(f'{version} {target} {kernel} {nonce}') == 1


def guest_kernel_package(sock, expected):
    command = (
        "if [ -f /lib/apk/db/installed ]; then "
        "awk -F: '$1==\"P\" {k=($2==\"kernel\")} k && $1==\"V\" {print $2}' /lib/apk/db/installed; "
        "else opkg status kernel | sed -n 's/^Version: //p'; fi"
    )
    status, text = serial(sock, command)
    observed = [line.strip() for line in text.splitlines() if line.strip() in versions(expected)]
    if status or len(observed) != 1:
        raise RuntimeError(f"Guest kernel package does not match the expected ABI: {text}")
    return observed[0]


def upgrade_guest(sock, vm, log, report, first, manifest):
    version, arch = manifest['version'], manifest['target']
    stamp=secrets.token_hex(16)
    setup=(f"mkdir -p /mnt/trial && mount -t ext4 -o ro,noload /dev/vdb /mnt/trial && "
           f"cp /mnt/trial/upgrade.img.gz /tmp/trial.img.gz && umount /mnt/trial && "
           f"echo {stamp} > /etc/xxtx-upgrade-trial && echo /etc/xxtx-upgrade-trial >> /etc/sysupgrade.conf && "
           f"sysupgrade -T /tmp/trial.img.gz && sysupgrade -b /tmp/trial-backup.tgz && "
           f"tar -tzf /tmp/trial-backup.tgz | grep -F 'etc/xxtx-upgrade-trial'")
    status, evidence=serial(sock,setup,120)
    (report/'upgrade-preflight.log').write_text(evidence)
    if status: raise RuntimeError('Guest sysupgrade test or backup failed')
    offset = log.stat().st_size
    status,_=serial(sock,"(sleep 3; sysupgrade /tmp/trial.img.gz) </dev/null >/dev/console 2>&1 &",12)
    if status: raise RuntimeError('Guest refused to start sysupgrade')
    second=ready(sock,vm,log,offset,first)
    status, evidence=serial(sock,". /etc/openwrt_release; printf '%s %s %s %s' \"$DISTRIB_RELEASE\" \"$DISTRIB_TARGET\" \"$(uname -r)\" \"$(cat /etc/xxtx-upgrade-trial)\"")
    if status or not retained_identity(evidence, version, arch, manifest['kernel']['version'], stamp):
        raise RuntimeError(f'Upgraded guest identity or retained configuration mismatch: {evidence}')
    return second


def candidate_image(firmware, manifest, arch):
    params={'x86/64':('combined','qemu-system-x86_64',['-machine','q35','-cpu','max']),
        'armsr/armv8':('combined-efi','qemu-system-aarch64',['-machine','virt','-cpu','cortex-a57','-bios',
                                                       '/usr/share/qemu-efi-aarch64/QEMU_EFI.fd'])}
    kind,qemu,flags=params[arch]
    candidates=[i for i in manifest['images'] if (i['type'],i['filesystem'])==(kind,'ext4')]
    if len(candidates)!=1:
        raise ValueError('Missing unique ext4 image for upgrade trial')
    name=candidates[0]['name']
    if digest(firmware/name)!=candidates[0]['sha256']:
        raise ValueError('Candidate digest differs from verified manifest')
    return name, candidates[0]['sha256'], qemu, flags


def verify(firmware, report):
    manifest=json.loads((firmware/'upgrade.json').read_text())
    arch,version=manifest['target'],manifest['version']
    name, candidate, qemu, flags = candidate_image(firmware, manifest, arch)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp); sources=path/'upstream'; sources.mkdir(); media=path/'media'; media.mkdir()
        base,files,info=metadata(version,arch,sources)
        if not any(r['name']==name for r in info['profiles']['generic']['images']):
            raise ValueError('Upstream and candidate layouts do not match')
        stock=asset(base,files,name,path/'official.img.gz')
        with gzip.open(stock,'rb') as blob, (path/'guest.raw').open('wb') as disk:
            shutil.copyfileobj(blob,disk)
        shutil.copyfile(firmware/name,media/'upgrade.img.gz')
        payload=path/'payload.ext4'
        run('truncate','-s',str((media/'upgrade.img.gz').stat().st_size*2+16*1024**2),payload)
        run('mkfs.ext4','-q','-d',media,payload)
        sock=path/'serial.sock'
        qmp=path/'qmp.sock'
        cmd=[qemu,*flags,'-smp','2','-m','768','-display','none','-monitor','none','-qmp',f'unix:{qmp},server=on,wait=off','-nic','none',
             '-chardev',f'socket,id=s,path={sock},server=on,wait=off,logfile={report / "upgrade-console.log"}',
             '-serial','chardev:s','-drive',f'file={path / "guest.raw"},format=raw,if=virtio',
             '-drive',f'file={payload},format=raw,if=virtio,readonly=on']
        started=time.monotonic()
        with subprocess.Popen(cmd) as vm:
            try:
                log = report / 'upgrade-console.log'
                first=ready(sock,vm,log)
                kernel_packages = {}
                if manifest['mode'] == 'full':
                    kernel_packages['stock'] = guest_kernel_package(sock, info['linux_kernel'])
                witness = None
                if 'diagnostics' in manifest['features']:
                    original_status, _ = serial(sock, 'command -v iperf3')
                    witness = dict(binary='iperf3', present_in_stock=original_status == 0)
                second = upgrade_guest(sock, vm, log, report, first, manifest)
                if manifest['mode'] == 'full':
                    kernel_packages['candidate'] = guest_kernel_package(sock, manifest['kernel'])
                    if kernel_packages['candidate'] != manifest['kernel_package']['version']:
                        raise RuntimeError('Upgraded disk differs from the source-built rootfs package database')
                if witness:
                    installed, _ = serial(sock, 'command -v iperf3 && iperf3 --version')
                    if installed:
                        raise RuntimeError('The upgraded diagnostic firmware is missing iperf3')
                    witness['present_after_upgrade'] = True
                return dict(name='sysupgrade with retained configuration',status='PASS',seconds=round(time.monotonic()-started,2),
                    detail=dict(target=arch,original='official same-release image',candidate=candidate,
                                before=first,after=second,version=version,retained=True,feature_witness=witness,kernel_packages=kernel_packages))
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                collect_failure(report, qmp, path/'guest.raw', arch, path)
                raise
            finally:
                vm.terminate()
                try: vm.wait(timeout=8)
                except subprocess.TimeoutExpired: vm.kill()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('firmware',type=Path)
    parser.add_argument('report',type=Path)
    args=parser.parse_args()
    args.report.mkdir(exist_ok=True)
    record=verify(args.firmware.resolve(),args.report.resolve())
    (args.report/'upgrade-test.json').write_text(json.dumps(record,indent=2)+'\n')
