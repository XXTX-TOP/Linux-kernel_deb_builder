"""Build one device from the signed OpenWrt release for its exact target."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT / 'profiles.json').read_text())
VERSIONS = ('25.12.6', '24.10.8')
BUILDSIGNER = '92C561DE55AE6552F3C736B82B0151090606D1D9'
TAGSIGNER = 'CB3D3FB8071DF89C179B0B43F1B767859CB2EBC7'


def run(*args, **kw):
    return subprocess.run(args, check=True, **kw)


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(chunk)
    return sha.hexdigest()


def fetch(url, path):
    tmp = path.with_suffix(path.suffix + '.part')
    run('curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
        '--retry', '4', '--connect-timeout', '20', '-o', tmp, url)
    tmp.replace(path)


def selections(target, device, edition, features):
    if target not in CATALOG['targets'] or not re.fullmatch(r'[a-z0-9][a-z0-9_.+-]{0,100}', device):
        raise ValueError('Invalid target or device profile')
    chosen = set(CATALOG['editions'][edition]) | set(filter(None, features.split(',')))
    if chosen - CATALOG['features'].keys():
        raise ValueError('Unknown feature')
    if {'offload', 'sqm'} <= chosen:
        raise ValueError('SQM and flow offload require separate policies')
    if 'virtio' in chosen and target not in ('x86/64', 'armsr/armv8'):
        raise ValueError('Virtual edition requires a virtual-machine target')
    packages = {'luci', 'luci-i18n-base-zh-cn'}
    for feature in chosen:
        packages.update(CATALOG['features'][feature])
    return sorted(chosen), sorted(packages)


def checksums(path):
    files = {}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r'([a-f0-9]{64}) [ *]([A-Za-z0-9_+.~-]+)', line)
        if match:
            sha, name = match.groups()
            if name in files:
                raise ValueError('Ambiguous upstream manifest')
            files[name] = sha
    return files


def asset(base, files, name, dest):
    expected = files[name]
    if not dest.is_file() or digest(dest) != expected:
        fetch(f'{base}/{name}', dest)
    if digest(dest) != expected:
        raise ValueError(f'Checksum mismatch for {name}')
    return dest


def signature(output, fingerprint):
    matches = [line.split()[2] for line in output.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
    if matches != [fingerprint]:
        raise ValueError('Unexpected OpenWrt signer')


def metadata(version, target, work):
    base = f'https://downloads.openwrt.org/releases/{version}/targets/{target}'
    for name in ['sha256sums', 'sha256sums.asc']:
        fetch(f'{base}/{name}', work / name)
    run('gpg', '--batch', '--dearmor', '--output', work / 'openwrt.gpg', ROOT / 'keys/build.asc')
    status = run('gpgv', '--status-fd=1', '--keyring', work / 'openwrt.gpg', work / 'sha256sums.asc',
                 work / 'sha256sums', stdout=subprocess.PIPE, text=True)
    signature(status.stdout, BUILDSIGNER)
    files = checksums(work / 'sha256sums')
    for name in ('profiles.json', 'feeds.buildinfo', 'version.buildinfo', 'config.buildinfo'):
        asset(base, files, name, work / name)
    info = json.loads((work / 'profiles.json').read_text())
    if (info['target'], info['version_number']) != (target, version):
        raise ValueError('Release metadata and requested target differ')
    return base, files, info


def overlay(work, features):
    path = work / 'overlay'
    path.mkdir()
    if 'offload' in features:
        settings = path / 'etc/uci-defaults/85-xxtx-performance'
        settings.parent.mkdir(parents=True)
        settings.write_text("#!/bin/sh\nuci set firewall.@defaults[0].flow_offloading=1\n"
                            "uci set network.globals.packet_steering=1\nuci commit firewall\nuci commit network\n")
        settings.chmod(0o755)
    return path


def tool_archive(base, files, mode, work, cache, family='openwrt'):
    prefix = family + '-' + mode + '-'
    names = [n for n in files if n.startswith(prefix) and re.search(r'\.Linux-x86_64\.tar\.(xz|zst)$', n)]
    if len(names) != 1:
        raise ValueError(f'Expected one official {mode} archive')
    name = names[0]
    cache.mkdir(exist_ok=True, parents=True)
    archive = asset(base, files, name, cache / name)
    tool = work / mode
    tool.mkdir()
    run('tar', '-xf', archive, '-C', tool, '--strip-components=1')
    return tool


def imagebuilder(tool, args, output):
    # The package downloader inside upstream's ImageBuilder can receive truncated
    # responses even when the signed target catalog itself was fetched correctly.
    for target in (['manifest'], ['image', 'JSON_OVERVIEW_IMAGE_INFO=1']):
        for attempt in range(3):
            result = subprocess.run([*args, *target], cwd=tool, capture_output=True)
            sys.stderr.buffer.write(result.stderr)
            if target[0] == 'image' or result.returncode:
                sys.stdout.buffer.write(result.stdout)
            if result.returncode == 0:
                if target[0] == 'manifest':
                    output.write_bytes(result.stdout)
                break
            if attempt == 2 or not re.search(
                rb'unexpected end of file|connection (?:reset|timed out)|wget: exited with error [458]',
                result.stderr + result.stdout, re.I
            ):
                result.check_returncode()
            print('Retrying ImageBuilder package retrieval', file=sys.stderr, flush=True)
            time.sleep(5 * (attempt + 1))


def source_build(opts, work, packages, overlay_path, cache):
    tree = work / 'source'
    home = work / 'gnupg'
    home.mkdir(mode=0o700)
    env = dict(os.environ, GNUPGHOME=str(home))
    run('gpg', '--batch', '--import', ROOT / 'keys/source.asc', env=env)
    run('git', 'clone', '--branch', 'v' + opts.version, '--depth', '2', '--single-branch',
        'https://github.com/openwrt/openwrt.git', tree)
    sig = run('git', 'verify-tag', '--raw', 'v' + opts.version, cwd=tree, env=env,
              stderr=subprocess.PIPE, text=True)
    signature(sig.stderr, TAGSIGNER)
    head = run('git', 'rev-parse', 'HEAD', cwd=tree, capture_output=True, text=True).stdout.strip()
    parents = run('git', 'show', '-s', '--format=%P', 'HEAD', cwd=tree, capture_output=True, text=True).stdout.split()
    upstream_build = (work / 'version.buildinfo').read_text().strip().split('-')[-1]
    if not re.fullmatch(r'[a-f0-9]{10,40}', upstream_build) or not any(
        commit.startswith(upstream_build) for commit in (head, *parents)
    ):
        raise ValueError('OpenWrt signed build and source commit disagree')
    (work / 'source-commit').write_text(head + '\n')
    feeds = (work / 'feeds.buildinfo').read_text()
    if not all(re.fullmatch(r'src-git(?:-full)? [a-z0-9_-]+ https://\S+\^[0-9a-f]{40}', s) for s in feeds.splitlines()):
        raise ValueError('Full source builds require feeds pinned by the upstream release')
    (tree / 'feeds.conf').write_text(feeds)
    run('scripts/feeds', 'update', '-a', cwd=tree)
    # Install just the selected feed packages and their dependencies. Unrelated
    # optional feed packages can have mutually recursive Kconfig dependencies.
    wanted = sorted(set(packages) - {'luci-i18n-base-zh-cn'} | {'luci-base'})
    run('scripts/feeds', 'install', *wanted, cwd=tree)
    config = ['CONFIG_TARGET_' + opts.target.split('/')[0] + '=y',
              'CONFIG_TARGET_' + opts.target.replace('/', '_') + '=y',
              'CONFIG_TARGET_' + opts.target.replace('/', '_') + '_DEVICE_' + opts.device + '=y',
              'CONFIG_DEVEL=y', 'CONFIG_CCACHE=y', 'CONFIG_LUCI_LANG_zh_Hans=y'] + [f'CONFIG_PACKAGE_{name}=y' for name in packages]
    config += ['CONFIG_IMAGEOPT=y', 'CONFIG_VERSIONOPT=y', 'CONFIG_VERSION_FILENAMES=y',
               f'CONFIG_VERSION_NUMBER="{opts.version}"', 'CONFIG_JSON_OVERVIEW_IMAGE_INFO=y']
    if opts.target in ('x86/64', 'armsr/armv8'):
        config += ['CONFIG_TARGET_ROOTFS_EXT4FS=y', 'CONFIG_TARGET_IMAGES_GZIP=y', 'CONFIG_GRUB_EFI_IMAGES=y']
        if opts.target == 'x86/64':
            config += ['CONFIG_GRUB_IMAGES=y']
    (tree / '.config').write_text('\n'.join(config) + '\n')
    shutil.copytree(overlay_path, tree / 'files', dirs_exist_ok=True)
    cache.mkdir(exist_ok=True, parents=True)
    (tree / 'dl').symlink_to(cache)
    objects = cache.parent / 'ccache'
    objects.mkdir(exist_ok=True)
    (tree / '.ccache').symlink_to(objects)
    build_env = dict(os.environ, CCACHE_COMPILERCHECK='content', CCACHE_MAXSIZE='1G')
    run('make', 'defconfig', cwd=tree)
    config_lines = set((tree / '.config').read_text().splitlines())
    if set(config) - config_lines:
        raise ValueError(f'Unavailable source configuration: {sorted(set(config) - config_lines)}')
    run('make', '-j4', 'download', cwd=tree)
    run('make', '-j4', cwd=tree, env=build_env)
    return tree


def firmware_outputs(opts, info, tool):
    result = tool / 'bin/targets' / opts.target
    found = sorted((tool / 'bin').rglob('xxtx-platform*.apk' if opts.version.startswith('25.') else 'xxtx-platform*.ipk')) if opts.mode == 'sdk' else sorted(result.glob('openwrt-*'))
    if opts.mode == 'sdk':
        ext = 'apk' if opts.version.startswith('25.') else 'ipk'
        ui = list((tool / 'bin').rglob('luci-app-xxtx-upgrade*.' + ext))
        if len(ui) != 1 or len(found) != 1:
            raise ValueError('Expected exactly one CLI and one LuCI package')
        found += ui
    firmware = [p for p in found if p.is_file() and (opts.mode == 'sdk' or p.name.startswith(info['profiles'][opts.device]['image_prefix'] + '-'))]
    if not firmware or (opts.mode != 'sdk' and not any(p.name.endswith(('.img.gz', '.itb', '.bin', '.ubi', '.trx')) for p in firmware)):
        names = sorted(path.name for path in result.iterdir()) if result.is_dir() else []
        raise ValueError(f"No matching device firmware or SDK package in {result}. Produced files: {names}")
    return result, firmware


def verify_full_profile(opts, result, info):
    built = json.loads((result / 'profiles.json').read_text())
    if (built['target'], built['version_number'], built['profiles'][opts.device]['image_prefix']) != (
        opts.target, opts.version, info['profiles'][opts.device]['image_prefix']
    ) or built['linux_kernel']['version'] != info['linux_kernel']['version']:
        raise ValueError('Compiled release, device or kernel differs from the signed source request')
    digests = {item['name']: item['sha256'] for item in built['profiles'][opts.device]['images']}
    if not digests or any(not (result / name).is_file() or expected_digest != digest(result / name)
                          for name, expected_digest in digests.items()):
        raise ValueError('Compiled images differ from the source build profile manifest')
    return built


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['catalog', 'imagebuilder', 'sdk', 'full'])
    parser.add_argument('--target', choices=CATALOG['targets'], required=True)
    parser.add_argument('--version', choices=VERSIONS, default=VERSIONS[0])
    parser.add_argument('--device', default='generic')
    parser.add_argument('--edition', choices=CATALOG['editions'], default='standard')
    parser.add_argument('--features', default='')
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache', type=Path, default=Path('.openwrt-cache'))
    opts = parser.parse_args()
    features, packages = selections(opts.target, opts.device, opts.edition, opts.features)
    work, out, cache = opts.work.resolve(), opts.output.resolve(), opts.cache.resolve()
    work.mkdir(parents=True)
    out.mkdir(parents=True)
    start = time.monotonic()
    base, files, info = metadata(opts.version, opts.target, work)
    for name in ('sha256sums', 'sha256sums.asc', 'profiles.json', 'feeds.buildinfo', 'config.buildinfo', 'version.buildinfo'):
        shutil.copyfile(work / name, out / ('upstream-' + name))
    if opts.mode == 'catalog':
        return
    if opts.device not in info['profiles']:
        raise ValueError('Device profile absent from signed target catalog')
    filesdir = overlay(work, features)
    if opts.mode == 'full':
        tool = source_build(opts, work, packages, filesdir, cache / 'dl')
        shutil.copyfile(tool / '.config', out / 'source.config')
        shutil.copyfile(work / 'source-commit', out / 'source-commit')
    else:
        tool = tool_archive(base, files, opts.mode, work, cache)
    if opts.mode == 'imagebuilder':
        args = ['make', 'PROFILE=' + opts.device, 'PACKAGES=' + ' '.join(packages), 'FILES=' + str(filesdir)]
        imagebuilder(tool, args, out / 'resolved-packages.txt')
    elif opts.mode == 'sdk':
        shutil.copytree(ROOT / 'packages/xxtx-platform', tool / 'package/xxtx-platform')
        run('gpg', '--batch', '--dearmor', '-o', tool / 'package/xxtx-platform/files/release.gpg', ROOT.parent / 'keys/release.asc')
        shutil.copytree(ROOT / 'packages/luci-app-xxtx-upgrade', tool / 'package/luci-app-xxtx-upgrade')
        run('make', 'defconfig', cwd=tool, stdin=subprocess.DEVNULL)
        run('make', '-j4', 'package/xxtx-platform/compile', 'package/luci-app-xxtx-upgrade/compile', 'V=s', cwd=tool)
    result, firmware = firmware_outputs(opts, info, tool)
    if opts.mode == 'full':
        info = verify_full_profile(opts, result, info)
    records = []
    for path in firmware:
        shutil.copyfile(path, out / path.name)
        records.append(dict(name=path.name, bytes=path.stat().st_size, sha256=digest(path)))
    data = dict(schema_version=1, version=opts.version, target=opts.target, device=opts.device,
                edition=opts.edition, features=features, requested_packages=packages, mode=opts.mode,
                build=info['version_code'], kernel=info['linux_kernel'], source=base,
                source_date_epoch=info['source_date_epoch'], signer=BUILDSIGNER, files=records,
                seconds=round(time.monotonic()-start, 2))
    (out / 'firmware.json').write_text(json.dumps(data, indent=2) + '\n')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
