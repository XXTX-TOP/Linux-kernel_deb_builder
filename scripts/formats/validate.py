"""Verify a complete-format artifact and reject checksum paths outside its root."""
import hashlib
import json
import re
import sys
from pathlib import Path


def validate(root, arch):
    files = {}
    for line in (root / 'SHA256SUMS').read_text().splitlines():
        m = re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_/+.~-]+)', line)
        if not m or any(s in ('', '.', '..') for s in m[2].split('/')) or m[2] in files:
            raise ValueError('Invalid format checksum entry')
        files[m[2]] = m[1]
    actual = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
    if actual != set(files) | {'SHA256SUMS'}:
        raise ValueError('Unlisted or missing delivered file')
    for name, expected in files.items():
        with (root/name).open('rb') as handle:
            sha = hashlib.sha256()
            for block in iter(lambda:handle.read(1024*1024), b''):
                sha.update(block)
        if sha.hexdigest() != expected:
            raise ValueError('Invalid format package digest')
    info = json.loads((root/'input.json').read_text())
    if (info['arch'] != arch or not re.fullmatch(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?', info['version'])
        or not re.fullmatch(r'[a-f0-9]{40}',info['tested_commit']) or info['qemu_boot_passed'] is not True
        or info['compatibility_passed'] is not True):
        raise ValueError('Unexpected build identity')
    if len(list((root/'rpm').glob('*.rpm'))) != 2 or len(list(root.glob('*.tar.zst'))) != 1:
        raise ValueError('Expected RPM kernel, development package and TAR')
    if arch == 'amd64' and len(list((root/'pacman').glob('*.pkg.tar.zst'))) != 2:
        raise ValueError('Expected Pacman kernel and headers')


def validate_install(report, arch, distro, image, info):
    result = json.loads((report / 'report.json').read_text())
    if (result['schema_version'] != 1 or info['arch'] != arch or result['arch'] != arch or result['version'] != info['version']
            or result['environment'] != image or result['suite'] != 'RPM installation'
            or len(result['tests']) != 1 or result['tests'][0]['name'] != distro
            or result['tests'][0]['status'] != 'PASS' or result['tests'][0]['seconds'] <= 0):
        raise ValueError('Unexpected installation report')
    lines = (report / 'install.log').read_text(errors='replace').splitlines()
    if not lines or lines[-1] != "XXTX_RPM_VERIFIED " + info['kernelrelease']:
        raise ValueError('Missing completed RPM installation and removal checks')


if __name__ == '__main__':
    if sys.argv[1] == '--install':
        validate_install(Path(sys.argv[2]), *sys.argv[3:6], json.loads(Path(sys.argv[6]).read_text()))
    else:
        validate(Path(sys.argv[1]), sys.argv[2])
