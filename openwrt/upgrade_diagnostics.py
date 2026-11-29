"""Collect bounded VM and boot-partition evidence for a failed disposable sysupgrade."""
import hashlib
import json
import socket
import struct
import subprocess


def monitor_socket(sock, report):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(3)
        client.connect(str(sock))
        with client.makefile('rwb', buffering=0) as stream:
            if 'QMP' not in json.loads(stream.readline(65536)):
                raise ValueError('No QMP greeting')
            def command(name, arguments=None):
                stream.write((json.dumps({'execute':name, 'arguments':arguments or {}})+'\n').encode())
                for _ in range(16):
                    line = json.loads(stream.readline(65536))
                    if 'error' in line or 'return' in line:
                        return line
                raise ValueError('No QMP response')
            command('qmp_capabilities')
            details = {name:command(name) for name in ('query-status','query-cpus-fast')}
            details['registers'] = command('human-monitor-command', {'command-line':'info registers'})
            details['screenshot'] = command('screendump', {'filename':str(report/'failed-display.ppm')})
            (report/'qemu-status.json').write_text(json.dumps(details, indent=2)+'\n')


def bios_boot_files(disk, directory):
    """Inspect only the boot partition. The root filesystem can contain newly generated host keys."""
    with disk.open('rb') as stream:
        mbr = stream.read(512)
        offset, length = struct.unpack_from('<II', mbr, 454)
        if (mbr[510:] != b'\x55\xaa' or mbr[450] != 0x83 or
                not 0 < length*512 <= 64*1024**2 or (offset+length)*512 > disk.stat().st_size):
            raise ValueError('Unexpected BIOS partition layout')
        stream.seek(offset*512)
        part = directory/'boot.ext4'
        part.write_bytes(stream.read(length*512))
    def read_file(name):
        return subprocess.check_output(['debugfs','-R','cat '+name,str(part)], stderr=subprocess.DEVNULL, timeout=15)
    grub, image = read_file('/boot/grub/grub.cfg'), read_file('/boot/vmlinuz')
    if not grub or not image:
        raise ValueError('Missing GRUB configuration or kernel from upgraded BIOS disk')
    return {'mbr_partuuid':mbr[440:444][::-1].hex()+'-02', 'grub':grub[:16384].decode(errors='replace'),
            'vmlinuz_bytes':len(image), 'vmlinuz_sha256':hashlib.sha256(image).hexdigest()}


def collect(report, sock, disk, arch, path):
    failures = []
    try:
        monitor_socket(sock, report)
    except (OSError, ValueError) as exc:
        failures.append(str(exc))
    if arch == 'x86/64':
        try:
            record = bios_boot_files(disk, path)
            (report/'upgraded-boot-files.json').write_text(json.dumps(record, indent=2)+'\n')
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            failures.append(str(exc))
    if failures:
        (report/'diagnostic-errors.json').write_text(json.dumps(failures)+'\n')
