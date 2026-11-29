"""Build an ImmortalWrt release from its independently authenticated device catalog."""
import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('firmware_tools', HERE.parent / 'openwrt/build.py')
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
STABLE = '25.12.2'
KEY_ID = '467a35c14d7fbc5c'
TARGET = 'x86/64'


def catalog(work):
    base = f'https://downloads.immortalwrt.org/releases/{STABLE}/targets/{TARGET}'
    for name in ('sha256sums', 'sha256sums.sig'):
        helpers.fetch(f'{base}/{name}', work / name)
    # The 25.12 release source pins immortalwrt/keyring at 14e1f88b521f6466dfcc06b055646cfa25e8e02f.
    helpers.run('signify-openbsd', '-V', '-p', HERE / 'keys/25.12.pub', '-x', work / 'sha256sums.sig', '-m', work / 'sha256sums')
    files = helpers.checksums(work / 'sha256sums')
    for name in ('profiles.json', 'feeds.buildinfo', 'version.buildinfo', 'config.buildinfo'):
        helpers.asset(base, files, name, work / name)
    data = json.loads((work / 'profiles.json').read_text())
    if (data['target'], data['version_number']) != (TARGET, STABLE) or not data['linux_kernel']['vermagic']:
        raise ValueError('Unexpected ImmortalWrt target or kernel ABI')
    return base, files, data


def build(mode, device, work, out):
    work.mkdir(parents=True)
    out.mkdir(parents=True)
    start = time.monotonic()
    base, files, data = catalog(work)
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.+-]{0,100}', device) or device not in data['profiles']:
        raise ValueError('Device missing from the authenticated ImmortalWrt release')
    for name in ('sha256sums', 'sha256sums.sig', 'profiles.json', 'config.buildinfo', 'version.buildinfo', 'feeds.buildinfo'):
        shutil.copyfile(work / name, out / ('upstream-' + name))
    record = dict(schema_version=1, distribution='immortalwrt', version=STABLE, target=TARGET, device=device,
                  mode=mode, signer=KEY_ID, features=[], kernel=data['linux_kernel'], source=base, files=[])
    if mode != 'inspect':
        tool = helpers.tool_archive(base, files, mode, work, work / 'downloads', family='immortalwrt')
        if mode == 'sdk':
            package = 'xxtx-immortal-info'
            shutil.copytree(HERE / 'package' / package, tool / 'package' / package)
            helpers.run('make', 'defconfig', cwd=tool, stdin=subprocess.DEVNULL)
            helpers.run('make', '-j4', 'package/' + package + '/compile', 'V=s', cwd=tool)
            assets = list((tool / 'bin').rglob(package + '-*.apk'))
        else:
            args = ['make', 'PROFILE=' + device]
            with (out / 'resolved-packages.txt').open('w') as stream:
                helpers.run(*args, 'manifest', cwd=tool, stdout=stream)
            helpers.run(*args, 'image', 'JSON_OVERVIEW_IMAGE_INFO=1', cwd=tool)
            directory = tool / 'bin' / 'targets' / TARGET
            assets = list(directory.glob(data['profiles'][device]['image_prefix'] + '-ext4-combined.img.gz'))
        if len(assets) != 1 or not assets[0].is_file() or assets[0].stat().st_size == 0:
            raise ValueError(f'Expected one native {mode} output from ImmortalWrt')
        path = assets[0]
        shutil.copyfile(path, out / path.name)
        record['files'].append(dict(name=path.name, bytes=path.stat().st_size, sha256=helpers.digest(path)))
    record['seconds'] = round(time.monotonic() - start, 2)
    (out / 'firmware.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['sdk', 'imagebuilder', 'inspect'])
    parser.add_argument('--device', required=True)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    build(args.mode, args.device, args.work.resolve(), args.output.resolve())
