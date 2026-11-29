"""Prepare a native package feed from an authenticated and successful SDK build."""
import argparse
import json
import re
import shutil
from pathlib import Path

from build import BUILDSIGNER, VERSIONS, asset, checksums, digest, tool_archive

PACKAGES = ('xxtx-platform', 'luci-app-xxtx-upgrade')


def prepare(firmware, lab, output, run, commit, repository):
    info = json.loads((firmware / 'firmware.json').read_text())
    profile = json.loads((firmware / 'upstream-profiles.json').read_text())
    report = json.loads((lab / 'report.json').read_text())
    version, target = info['version'], info['target']
    if version not in VERSIONS or target != 'x86/64' or info['mode'] != 'sdk' or info['signer'] != BUILDSIGNER:
        raise ValueError('Expected a supported native x86 OpenWrt SDK')
    if (profile['version_number'], profile['target'], profile['linux_kernel']) != (version, target, info['kernel']):
        raise ValueError('SDK and signed upstream catalog disagree')
    if ((report['suite'], report['arch'], report['version']) != ('OpenWrt', target, version)
        or not any(t['name'] == 'sdk' and t['status'] == 'PASS' for t in report['tests'])
        or any(t['status'] in ('FAIL', 'ERROR') for t in report['tests'])):
        raise ValueError('Missing successful matching SDK test')
    native = 'apk' if version.startswith('25.') else 'ipk'
    suffix = r'-[0-9][\w.+~-]*\.apk' if native == 'apk' else r'_[0-9][\w.+~-]*_(?:all|x86_64)\.ipk'
    records = info['files']
    if len(records) != len(PACKAGES):
        raise ValueError('Expected both SDK packages')
    files = []
    for pkg in PACKAGES:
        matches = [r for r in records if re.fullmatch(re.escape(pkg) + suffix, r['name'])]
        if len(matches) != 1:
            raise ValueError('Invalid SDK package set')
        row = matches[0]
        path = firmware / row['name']
        if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size == row['bytes'] <= 16*1024**2 or digest(path) != row['sha256']:
            raise ValueError('Local file differs from SDK build')
        files.append(path)
    output.mkdir()
    for path in files:
        shutil.copyfile(path, output / path.name)
    manifest = dict(version=version, target=target, kernel=info['kernel'], repository=repository,
                    run_id=run, commit=commit, format=native, input_packages=records,
                    evidence=f'https://github.com/{repository}/actions/runs/{run}')
    (output / 'feed.json').write_text(json.dumps(manifest, indent=2) + '\n')


def tools(firmware, work):
    info = json.loads((firmware / 'firmware.json').read_text())
    base = f"https://downloads.openwrt.org/releases/{info['version']}/targets/x86/64"
    sums = checksums(firmware / 'upstream-sha256sums')
    work.mkdir()
    tool_archive(base, sums, 'sdk', work, work / 'cache')
    name = f"openwrt-{info['version']}-x86-64-rootfs.tar.gz"
    asset(base, sums, name, work / 'rootfs.tar.gz')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    p = parser.add_subparsers(dest='action', required=True)
    a = p.add_parser('prepare')
    for arg in ('firmware', 'lab', 'output'):
        a.add_argument(arg, type=Path)
    a.add_argument('run', type=int)
    a.add_argument('commit')
    a.add_argument('repository')
    a = p.add_parser('tools')
    a.add_argument('firmware', type=Path)
    a.add_argument('work', type=Path)
    args = vars(parser.parse_args())
    {'prepare': prepare, 'tools': tools}[args.pop('action')](**args)
