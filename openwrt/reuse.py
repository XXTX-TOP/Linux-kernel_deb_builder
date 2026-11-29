"""Resolve an identical, signed firmware release with its original test provenance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from build import ROOT, VERSIONS, digest, metadata, selections


def recipe(revision):
    files = subprocess.check_output(['git', 'ls-tree', '-rz', revision, '--', 'openwrt',
        '.github/workflows/openwrt-build.yml', '.github/workflows/openwrt-release.yml', 'scripts/xolt/support-deps.sh', 'keys/release.asc'])
    if not files:
        raise ValueError('Firmware build inputs are missing')
    return hashlib.sha256(files).hexdigest()


def matches(info, expected, row, repository):
    tag = row['tag_name']
    number = info.get('run_id')
    if (not isinstance(number, int) or number <= 0 or tag != f"openwrt-v{expected['version']}-r{number}"
        or info.get('evidence') != f'https://github.com/{repository}/actions/runs/{number}'
        or any(info.get(k) != v for k,v in expected.items())):
        return False
    assets = {a['name']:a for a in row['assets'] if a['state'] == 'uploaded'}
    images = info.get('images')
    base = f'https://github.com/{repository}/releases/download/{tag}/'
    return bool(images) and all(
        re.fullmatch(r'[a-zA-Z0-9._+-]+', i['name']) and re.fullmatch(r'[a-f0-9]{64}', i['sha256'])
        and i['name'] in assets and assets[i['name']]['browser_download_url'] == base+i['name']
        and assets[i['name']]['digest'] == 'sha256:'+i['sha256'] and assets[i['name']]['size'] == i['bytes']
        for i in images)


def lookup(args):
    features, _ = selections(args.target, args.device, args.edition, args.features)
    repo = args.repository
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Invalid source repository')
    listing = json.loads(subprocess.check_output(['gh','api','--paginate','--slurp',f'repos/{repo}/releases?per_page=100']))
    pattern = r'openwrt-v'+re.escape(args.version)+r'-r[1-9][0-9]*'
    releases = [r for page in listing for r in page if not r['draft'] and not r['prerelease'] and re.fullmatch(pattern,r['tag_name'])]
    if not releases:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        metadata(args.version, args.target, root)
        key = root/'release.gpg'
        subprocess.run(['gpg','--batch','--dearmor','-o',key,ROOT.parent/'keys/release.asc'],check=True)
        expected = dict(version=args.version, target=args.target, device=args.device, edition=args.edition,
                        features=features, mode=args.mode, recipe=recipe('HEAD'), upstream_manifest=digest(root/'sha256sums'))
        for row in releases:
            tag=row['tag_name']
            dest=root/tag
            subprocess.run(['gh','release','download',tag,'--repo',repo,'-D',dest,'-p','upgrade.json','-p','upgrade.json.sig'],check=True)
            subprocess.run(['gpgv','--keyring',key,dest/'upgrade.json.sig',dest/'upgrade.json'],check=True)
            info=json.loads((dest/'upgrade.json').read_text())
            if matches(info, expected, row, repo):
                return tag,info['evidence']
    return None


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('target','device','edition','features','repository'):
        parser.add_argument('--'+field,required=True)
    parser.add_argument('--version',choices=VERSIONS,required=True)
    parser.add_argument('--mode',choices=('full','imagebuilder'),required=True)
    args=parser.parse_args()
    result=lookup(args)
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        print('reused='+str(result is not None).lower(),file=output)
    if result:
        tag,evidence=result
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as summary:
            print(f'Reused signed firmware [{tag}](https://github.com/{args.repository}/releases/tag/{tag}). '
                  f'[Original build and network validation]({evidence}).', file=summary)
