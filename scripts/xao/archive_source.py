"""Verify an original archive or patch against kernel.org's signed directory checksums."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from kernel_history import MAINLINE, RC, ROOT, TAG_PAGE, sources

AUTOSIGNER = 'B8868C80BA62A1FFFAF5FDA9632D3A06589DA6B1'
WKD = 'https://www.kernel.org/.well-known/openpgpkey/hu/ew8uiogxwri7d3fuioqgt7u1d5sngorx'


def archive_name(version, url):
    if not url.startswith(ROOT):
        raise ValueError('Expected kernel.org archive URL')
    folder, sep, href = url[len(ROOT):].rpartition('/')
    if not sep or not re.fullmatch(r'[A-Za-z0-9.-]+(?:/[A-Za-z0-9.-]+)*', folder) or '..' in folder.split('/'):
        raise ValueError('Invalid archive directory')
    if not re.fullmatch(r'[A-Za-z0-9.+%-]+', href) or not any(
            v == version for v, _, _ in sources(folder + '/', [href])):
        raise ValueError('Archive name does not match the requested version')
    return unquote(href)


def download(url, dest):
    subprocess.run(['curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL', '--retry', '3',
                    '--connect-timeout', '20', '--max-time', '480', '-o', str(dest), url], check=True)


def verify(version, url, work):
    name = archive_name(version, url)
    assets = work / 'assets'
    assets.mkdir(parents=True, exist_ok=True)
    try:
        download(WKD, work / 'signer.gpg')
    except subprocess.CalledProcessError:
        download(WKD.replace('www.kernel.org', 'kernel.org'), work / 'signer.gpg')
    signed = assets / 'sha256sums.asc'
    download(url.rsplit('/', 1)[0] + '/sha256sums.asc', signed)
    signed_text = subprocess.run(['gpgv', '--keyring', str((work / 'signer.gpg').resolve()),
                                  '--status-fd', '2', '--output', '-', str(signed)],
                                 check=True, capture_output=True, text=True)
    status = signed_text.stderr
    fingerprints = re.findall(r'^\[GNUPG:\] VALIDSIG ([A-F0-9]+) ', status, re.MULTILINE)
    if fingerprints != [AUTOSIGNER]:
        raise ValueError('Unrecognized checksum signer')
    sums = re.findall(r'^([0-9a-f]{64}) [ *]' + re.escape(name) + r'$', signed_text.stdout, re.MULTILINE)
    if len(sums) != 1:
        raise ValueError(f'Missing or ambiguous signed checksum for {name}')
    package = assets / name
    download(url, package)
    with package.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != sums[0]:
            raise ValueError(f'Archive checksum mismatch for {name}')
    print(f'Linux {version}: {sums[0]}  {name}')


def archive_tag(version, url, oid, work):
    if not re.fullmatch(RC, version) or url != TAG_PAGE + version or not re.fullmatch(r'[a-f0-9]{40}', oid):
        raise ValueError('Invalid mainline tag selection')
    assets = work / 'assets'
    assets.mkdir(parents=True, exist_ok=True)
    home = work / 'gnupg'
    home.mkdir(mode=0o700)
    env = dict(os.environ, GNUPGHOME=str(home.resolve()))
    key = work / 'torvalds.gpg'
    download('https://www.kernel.org/.well-known/openpgpkey/hu/pf113mfnx1f3eb1yiwhsipa91xfc7o4x', key)
    subprocess.run(['gpg', '--batch', '--no-autostart', '--import', str(key)], check=True, env=env)
    repo = ['git', '-C', str(work / 'linux.git')]
    tag = 'v' + version
    subprocess.run(['git', 'init', '-q', '--bare', str(work / 'linux.git')], check=True)
    subprocess.run([*repo, 'fetch', '--no-tags', '--depth=1', MAINLINE, 'refs/tags/' + tag], check=True)
    fetched = subprocess.check_output([*repo, 'rev-parse', 'FETCH_HEAD'], text=True).strip()
    if fetched != oid:
        raise ValueError('Upstream tag changed after the catalog scan')
    signature = subprocess.run([*repo, 'verify-tag', '--raw', oid], env=env, capture_output=True, text=True)
    signature.check_returncode()
    policy = Path(__file__).resolve().parents[2] / 'src/kernel_builder/upstream.py'
    record = work / 'signature-status'
    record.write_text(signature.stderr)
    signer = subprocess.check_output(['python3', str(policy), 'verified-signer', 'git-tag', str(record)], text=True).strip()
    with (assets / 'signed-tag.txt').open('wb') as f:
        subprocess.run([*repo, 'cat-file', 'tag', oid], stdout=f, check=True)
    commit = subprocess.check_output([*repo, 'rev-parse', oid + '^{commit}'], text=True).strip()
    target = assets / f'linux-{version}.tar.gz'
    subprocess.run([*repo, 'archive', '--format=tar.gz', '--prefix=linux/', '--output=' + str(target.resolve()), commit],
                   check=True)
    with gzip.open(target, 'rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    (assets / 'source.json').write_text(json.dumps(dict(version=version, tag=oid, commit=commit, signer=signer,
                                                       tar_sha256=digest), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version')
    parser.add_argument('url')
    parser.add_argument('work', type=Path)
    parser.add_argument('--tag-object', default='')
    args = parser.parse_args()
    if args.tag_object:
        archive_tag(args.version, args.url, args.tag_object, args.work)
    else:
        verify(args.version, args.url, args.work)
