"""Bind a public firmware manifest to one authenticated build and its network tests."""
import argparse
import json
import re
from pathlib import Path

from build import BUILDSIGNER, VERSIONS, digest
from full_abi import inspect as inspect_native_abi
from reuse import recipe


def validated(firmware, lab, run_id, commit, repository):
    info = json.loads((firmware / 'firmware.json').read_text())
    report = json.loads((lab / 'report.json').read_text())
    target, version, device = (info[key] for key in ('target', 'version', 'device'))
    if (target not in ('x86/64', 'armsr/armv8') or device != 'generic' or version not in VERSIONS
        or info['signer'] != BUILDSIGNER or info['mode'] not in ('full', 'imagebuilder')
        or report['suite'] != 'OpenWrt' or (report['arch'], report['version']) != (target, version)):
        raise ValueError('Production firmware requires a matching virtual device and a bootable firmware build')
    results = {row['name']: row['status'] for row in report['tests']}
    if len(results) != len(report["tests"]):
        raise ValueError("Ambiguous duplicate network test result")
    required = {info['mode'], 'LAN DHCP', 'IPv4 NAT forwarding', 'Forwarded DNS', 'tcp throughput',
                'udp throughput', 'QEMU network validation'}
    if any(results.get(name) != 'PASS' for name in required) or any(v in ('FAIL','ERROR') for v in results.values()):
        raise ValueError('Network verification is incomplete')
    profile = json.loads((firmware / 'upstream-profiles.json').read_text())
    native = info['kernel']
    official = profile['linux_kernel']
    same_series = (native['version'], native['release']) == (official['version'], official['release'])
    if ((profile['version_number'], profile['target']) != (version, target) or not same_series
        or (info['mode'] == 'imagebuilder' and native != official)):
        raise ValueError('Firmware ABI or upstream catalog does not match')
    row = profile['profiles'][device]
    prefix = row['image_prefix'] + '-'
    indexed = {}
    for item in info['files']:
        name = item['name']
        if not name.startswith(prefix) or not re.fullmatch(r'[A-Za-z0-9_.+-]+', name) or name in indexed:
            raise ValueError('Invalid or duplicate firmware filename')
        if digest(firmware / name) != item['sha256'] or (firmware / name).stat().st_size != item['bytes']:
            raise ValueError('Firmware size or digest mismatch')
        indexed[name] = item
    source_abi = inspect_native_abi(firmware, indexed, row, info, profile) if info['mode'] == 'full' else {}
    allowed = set(indexed) | {'firmware.json', 'resolved-packages.txt', 'source.config', 'source-commit',
        'upstream-sha256sums', 'upstream-sha256sums.asc', 'upstream-config.buildinfo','upstream-feeds.buildinfo',
        'upstream-version.buildinfo','upstream-profiles.json'}
    if any(not path.is_file() or path.is_symlink() or path.name not in allowed for path in firmware.iterdir()):
        raise ValueError('Unexpected file in firmware archive')
    variants = [{'name': item['name'], 'filesystem': item.get('filesystem'), 'type': item['type'],
                 'bytes': indexed[item['name']]['bytes'], 'sha256': indexed[item['name']]['sha256']}
                for item in row['images'] if item['name'] in indexed and item['type'] in ('sysupgrade','combined','combined-efi')]
    if not variants:
        raise ValueError('No device-specific upgrade or combined image')
    return dict(schema_version=1, version=version, target=target, device=device,
        supported_devices=row['supported_devices'], edition=info['edition'], features=info['features'], kernel=info['kernel'],
        build_commit=commit, mode=info['mode'], recipe=recipe(commit), upstream_manifest=digest(firmware/'upstream-sha256sums'),
        run_id=run_id, evidence=f'https://github.com/{repository}/actions/runs/{run_id}', images=variants, **source_abi)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('firmware', type=Path)
    parser.add_argument('lab', type=Path)
    parser.add_argument('run_id', type=int)
    parser.add_argument('commit')
    parser.add_argument('repository')
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.commit) or args.run_id <= 0:
        parser.error('Invalid build identity')
    data = validated(args.firmware, args.lab, args.run_id, args.commit, args.repository)
    (args.firmware / 'upgrade.json').write_text(json.dumps(data, indent=2) + '\n')
