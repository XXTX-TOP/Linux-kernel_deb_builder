#!/usr/bin/env python3
"""Resolve native mainline variants against pinned distribution and hardware catalogs."""
import argparse
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
HARDWARE = runpy.run_path(str(ROOT / 'scripts/cross-evidence.py'))['HARDWARE']
DISTRO = runpy.run_path(str(ROOT / 'scripts/distro-target.py'))


def configuration(target, distribution, hardware):
    suffix = '' if (distribution, hardware) == ('upstream', 'generic') else f'-{distribution}-{hardware}'
    fragments = []
    if suffix and target != 'all':
        fragments.append(f'configs/architectures/{target}.config')
        if distribution != 'upstream':
            family = DISTRO['TARGETS'][distribution]['os_id']
            fragments.extend(['configs/distributions/userland/common.config', f'configs/distributions/userland/{family}.config'])
        if hardware != 'generic':
            fragments.append(f'configs/hardware/{hardware}.config')
    return dict(target=target, suffix=suffix, fragments=fragments)


def resolve(architecture, distribution, hardware):
    if architecture not in ('amd64', 'arm64', 'all'):
        raise ValueError('Select a native architecture')
    targets = {'amd64', 'arm64'} if architecture == 'all' else {architecture}
    if hardware != 'generic':
        if HARDWARE.get(hardware) not in ('amd64', 'arm64'):
            raise ValueError('Select a native hardware profile')
        targets &= {HARDWARE[hardware]}
    if distribution != 'upstream':
        if distribution not in DISTRO['TARGETS']:
            raise ValueError('Unknown distribution target')
        available = DISTRO['TARGETS'][distribution]['images']
        targets &= set(available)
        for arch in targets:
            DISTRO['image'](distribution, arch)
    if not targets:
        raise ValueError(f'No native target matches {architecture}, {distribution}, {hardware}')
    target = 'all' if len(targets) == 2 else next(iter(targets))
    return configuration(target, distribution, hardware)



def check_identity(bundle, architecture, suffix):
    """Match the packaged release to the effective, isolated Kconfig suffix."""
    if not suffix:
        return
    info = json.loads((bundle / 'build-info.json').read_text())
    lines = (bundle / 'kernel.config').read_text().splitlines()
    prefix = 'CONFIG_LOCALVERSION="'
    local = [line[len(prefix):-1] for line in lines if line.startswith(prefix) and line.endswith('"')]
    if (len(local) != 1 or not local[0].startswith(f'-{architecture}-xxtxtop-')
            or not local[0].endswith(suffix) or not info['kernelrelease'].endswith(local[0])):
        raise ValueError('Packaged kernel release does not identify the selected native variant')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('architecture')
    p.add_argument('distribution')
    p.add_argument('hardware')
    p.add_argument('--check-bundle', type=Path, help='Require the packaged release to match its effective Kconfig')
    a = p.parse_args()
    try:
        selected = resolve(a.architecture, a.distribution, a.hardware)
        if a.check_bundle:
            check_identity(a.check_bundle, a.architecture, selected['suffix'])
        print(json.dumps(selected))
    except ValueError as error:
        p.error(str(error))
