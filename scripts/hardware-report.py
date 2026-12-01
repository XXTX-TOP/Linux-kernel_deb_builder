#!/usr/bin/env python3
"""Print a local Linux hardware and boot report suitable for review before sharing."""
import argparse
from datetime import datetime, timezone
import json
import platform
from pathlib import Path
import re
import subprocess

BUSES = ('pci', 'usb', 'platform', 'i2c', 'mmc', 'virtio', 'serio', 'soc')
PRIVATE = re.compile(
    r'(?i)(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}|(?:\d{1,3}\.){3}\d{1,3}'
    r'|(?:[a-f0-9]{0,4}:){2,}[a-f0-9]{0,4}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}'
    r'|(?:serial(?: number)?|service tag|s/n|asset tag)\s*[:=# ]|@|[a-f0-9]{16,}'
)
VIRTUAL = re.compile(r'QEMU|KVM|VMware|VirtualBox|Virtual Machine|Bochs|Xen|OpenStack|BHYVE|Parallels|Firecracker|Google Compute Engine|HVM domU|KubeVirt', re.I)


def description(value):
    value = ' '.join(value.split()).strip()
    if not value or len(value) > 128 or PRIVATE.search(value):
        return None
    return value


def read(path):
    try:
        with path.open('rb') as stream:
            return stream.read(65536).decode('utf-8', errors='replace').strip('\0\r\n ')
    except OSError:
        return ''


def detect_systemd():
    for exe in ('/usr/bin/systemd-detect-virt', '/bin/systemd-detect-virt'):
        if Path(exe).is_file():
            try:
                run = subprocess.run([exe], capture_output=True, text=True, timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                return None
            value = run.stdout.strip()
            if run.returncode == 1 and value == 'none':
                return 'none'
            if run.returncode == 0 and re.fullmatch('[a-z0-9-]{1,32}', value):
                return value
    return None


def cpu_inventory(root):
    # Select individual fields only. cpuinfo and the complete DMI or device trees never enter the report.
    cpu = {}
    flags = set()
    processors = set()
    for line in read(root / 'proc/cpuinfo').splitlines():
        key, sep, value = line.partition(':')
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key in ('flags', 'features'):
            flags.update(value.split())
        elif key == 'processor' and value.isdecimal():
            processors.add(value)
        elif key in ('model name', 'cpu model', 'hardware', 'uarch', 'vendor_id', 'cpu implementer', 'cpu part'):
            cpu.setdefault(key, description(value))
    # The online CPU list can be long. Count it without emitting CPU IDs or limiting the count to cpuinfo's first 64 KiB.
    online = read(root / 'sys/devices/system/cpu/online')
    count = len(processors) or None
    if re.fullmatch(r'\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*', online):
        ranges = [list(map(int, entry.split('-'))) for entry in online.split(',')]
        count = sum(values[-1] - values[0] + 1 for values in ranges)
    return cpu, flags, count


def collect(root, machine, release, virtualization, attest, expected=None):
    if attest and (not description(machine) or not description(release)):
        raise ValueError('The architecture and running kernel must be shareable for a physical-machine attestation.')
    if expected and release != expected:
        raise ValueError('The running kernel does not match --expected-kernel.')
    cpu, flags, count = cpu_inventory(root)
    dmi = root / 'sys/class/dmi/id'
    board = {key: description(read(dmi / key)) for key in ('sys_vendor', 'product_name', 'board_vendor', 'board_name')}
    dt = root / 'sys/firmware/devicetree/base'
    board['device_tree_model'] = description(read(dt / 'model'))
    virtual_hint = (virtualization not in (None, 'none') or 'hypervisor' in flags
                    or (root / '.dockerenv').exists() or (root / 'run/.containerenv').exists()
                    or bool(read(root / 'sys/hypervisor/type'))
                    or any(VIRTUAL.search(v) for v in board.values() if v))
    if attest and virtual_hint:
        raise ValueError('Virtualization was detected. A physical-machine attestation cannot be recorded here.')
    drivers = {}
    for bus in BUSES:
        bound = set()
        for device in (root / 'sys/bus' / bus / 'devices').glob('*'):
            try:
                name = (device / 'driver').readlink().name
            except OSError:
                continue
            if re.fullmatch(r'[a-zA-Z0-9_.-]{1,80}', name) and description(name):
                bound.add(name)
        if bound:
            drivers[bus] = sorted(bound)
    uptime = read(root / 'proc/uptime').split()
    return {
        'schema_version': 1, 'collected_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'environment': 'virtualized' if virtual_hint else ('physical_self_reported' if attest else 'unconfirmed'),
        'virtualization_probe': virtualization, 'architecture': description(machine), 'kernel_release': description(release),
        'cpu': {'model': cpu.get('model name') or cpu.get('cpu model') or cpu.get('hardware') or cpu.get('uarch'),
                'vendor': cpu.get('vendor_id') or cpu.get('cpu implementer'), 'part': cpu.get('cpu part'), 'online': count},
        'board': board, 'bound_drivers': drivers,
        'boot': {'running_kernel_observed': True, 'efi': (root / 'sys/firmware/efi').is_dir(),
                 'device_tree': dt.is_dir(), 'uptime_seconds': int(uptime[0].split('.')[0])
                 if uptime and re.fullmatch(r'\d+(\.\d+)?', uptime[0]) else None},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-kernel', help='Exact kernel release from the package being tested')
    parser.add_argument('--attest-physical', action='store_true',
                        help='I operated this physical machine and booted the reported kernel on it')
    args = parser.parse_args()
    if args.attest_physical and not args.expected_kernel:
        parser.error('A physical-machine attestation requires --expected-kernel from the selected package.')
    if platform.system() != 'Linux':
        parser.error('Run this collector on the booted Linux target.')
    try:
        report = collect(Path('/'), platform.machine(), platform.release(), detect_systemd(),
                         args.attest_physical, args.expected_kernel)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
