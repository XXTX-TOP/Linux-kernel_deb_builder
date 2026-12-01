#!/usr/bin/env python3
"""Verify requested configuration and inspect target ELF files inside a Debian package."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile


TARGETS = {"riscv64": (243, "riscv64"), "loong64": (258, "loongarch64")}
HARDWARE = {"hygon": "amd64", "zhaoxin": "amd64", "phytium": "arm64", "kunpeng": "arm64", "cix": "arm64",
            "loongson": "loong64", "xuantie": "riscv64", "spacemit": "riscv64"}


def plan(arch, hardware):
    if arch not in (*TARGETS, "all") or hardware != "generic" and HARDWARE.get(hardware) != arch:
        raise ValueError("Select the hardware's own architecture or choose generic for both")
    return {"arch": list(TARGETS) if arch == "all" else [arch]}


def config(path):
    values = {}
    for text in path.read_text().splitlines():
        enabled = re.fullmatch(r'(CONFIG_\w+)=(.*)', text)
        disabled = re.fullmatch(r'# (CONFIG_\w+) is not set', text)
        if enabled:
            values[enabled[1]] = enabled[2]
        elif disabled:
            values[disabled[1]] = 'n'
    return values


def check_config(effective, fragments):
    actual = config(effective)
    for path in fragments:
        for symbol, expected in config(path).items():
            if actual.get(symbol, 'n') != expected:
                raise ValueError(f'{path.name}: expected {symbol}={expected}, got {actual.get(symbol, "absent")}')


def elf_target(header, target):
    return len(header) >= 20 and header[:6] == b'\x7fELF\x02\x01' and int.from_bytes(header[18:20], 'little') == TARGETS[target][0]


def check_package(package, arch, kind):
    checked = []
    with subprocess.Popen(['dpkg-deb', '--fsys-tarfile', package], stdout=subprocess.PIPE) as proc:
        assert proc.stdout is not None
        with tarfile.open(fileobj=proc.stdout, mode='r|') as contents:
            for item in contents:
                if not item.isfile():
                    continue
                with contents.extractfile(item) as stream:
                    header = stream.read(20)
                if header.startswith(b'\x7fELF'):
                    if not elf_target(header, arch):
                        raise ValueError(f'{package.name}: wrong ELF architecture: {item.name}')
                    checked.append(item.name)
        with open(os.devnull, 'wb') as sink:
            shutil.copyfileobj(proc.stdout, sink)
        if proc.wait():
            raise ValueError(f'Unreadable package: {package}')
    expected = '/scripts/mod/modpost' if kind == 'headers' else '/dummy.ko'
    if not any(name.endswith(expected) for name in checked):
        raise ValueError(f'{package.name}: missing target ELF {expected}')
    print(f'{package.name}: {len(checked)} {arch} ELF files; verified {expected}')


PHASES = ("upstream signature and version", "effective Kconfig and hardware fragments",
          "cross compilation and Debian packaging", "Debian control and target ELF identity",
          "boot packaged image on QEMU virt using target PID 1")


def report(out, result):
    rows = []
    for line in (out / 'steps.tsv').read_text().splitlines():
        name, state, seconds = line.split('\t')
        rows.append(dict(name=name, status=state, seconds=int(seconds), detail='cross-build.log'))
    complete = [(row["name"], row["status"]) for row in rows] == [(name, "PASS") for name in PHASES]
    if result == 0 and not complete:
        raise ValueError("Cross-build success requires all five ordered, successful phase records")
    rows.append(dict(name='Vendor hardware', status='SKIP', detail='No physical system used in this job'))
    data = dict(schema_version=1, suite='cross-kernel', status='PASS' if result == 0 else 'FAIL',
                run_id=int(os.environ['GITHUB_RUN_ID']), commit=os.environ['GITHUB_SHA'], arch=os.environ['TARGET_ARCH'],
                profile='cross-virt', hardware=os.environ['HARDWARE'], version=os.environ['VERSION'], compiler='gcc',
                environment='Debian 13 amd64 cross toolchain, QEMU virt TCG', tests=rows)
    (out / 'report.json').write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True, dest='command')
    cmd = sub.add_parser('plan')
    cmd.add_argument('arch')
    cmd.add_argument('hardware')
    cmd = sub.add_parser('config')
    cmd.add_argument('effective', type=Path)
    cmd.add_argument('fragments', nargs='+', type=Path)
    cmd = sub.add_parser('package')
    cmd.add_argument('package', type=Path)
    cmd.add_argument('arch', choices=TARGETS)
    cmd.add_argument('kind', choices=['headers', 'image'])
    cmd = sub.add_parser('report')
    cmd.add_argument('out', type=Path)
    cmd.add_argument('result', type=int)
    args = p.parse_args()
    if args.command == 'plan':
        print(json.dumps(plan(args.arch, args.hardware)))
    elif args.command == 'config':
        check_config(args.effective, args.fragments)
    elif args.command == 'package':
        check_package(args.package, args.arch, args.kind)
    else:
        report(args.out, args.result)
