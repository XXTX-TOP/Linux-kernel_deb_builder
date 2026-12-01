"""Export verified virtual firmware download coordinates from immutable release assets."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def run(*cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def verify_images(images, assets):
    if not images:
        raise ValueError("Signed firmware manifest contains no images")
    for image in images:
        name = image["name"]
        asset = assets.get(name)
        if (not re.fullmatch(r"[a-zA-Z0-9._+-]+", name) or not asset or
                asset["size"] != image["bytes"] or asset.get("digest") != "sha256:" + image["sha256"]):
            raise ValueError("Public firmware asset differs from its signed manifest")


def main(repository, output):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Invalid repository')
    records = json.loads(run('gh', 'api', '--paginate', '--slurp',
        f'repos/{repository}/releases?per_page=100', capture_output=True, text=True).stdout)
    result = []
    with tempfile.TemporaryDirectory() as temp:
        key = Path(temp) / 'release.gpg'
        run('gpg', '--batch', '--dearmor', '-o', key, 'keys/release.asc')
        for row in (r for page in records for r in page):
            tag = row['tag_name']
            match = re.fullmatch(r'openwrt-v(\d+\.\d+\.\d+)-r([1-9]\d*)', tag)
            if not match or row['draft'] or row['prerelease']:
                continue
            dest = Path(temp) / tag
            dest.mkdir()
            run('gh', 'release', 'download', tag, '--repo', repository, '-D', dest, '-p', 'upgrade.json', '-p', 'upgrade.json.sig')
            run('gpgv', '--keyring', key, dest/'upgrade.json.sig', dest/'upgrade.json')
            info = json.loads((dest/'upgrade.json').read_text())
            if info.get('version') != match[1] or str(info.get('run_id')) != match[2]:
                raise ValueError('Release tag does not match signed firmware metadata')
            base = f'https://github.com/{repository}/releases/download/{tag}/'
            assets = {a["name"]: a for a in row["assets"] if a["state"] == "uploaded"
                      and a["browser_download_url"] == base + a["name"]}
            if not {"upgrade.json", "upgrade.json.sig", "SHA256SUMS", "SHA256SUMS.sig"} <= assets.keys():
                raise ValueError("Public release assets are incomplete")
            verify_images(info["images"], assets)
            result.append(dict(tag=tag, target=info['target'], device=info['device'], edition=info['edition'],
                version=info['version'], mode=info['mode'], kernel=info['kernel'],
                upstream_kmod_abi_matches=info.get('upstream_kmod_abi_matches', True), published_at=row['published_at'], url=base, evidence=info['evidence']))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'schema_version':1,'items':sorted(result,key=lambda r:r['published_at'],reverse=True)},
                                 separators=(',',':'))+'\n')


if __name__ == '__main__':
    main(sys.argv[1], Path(sys.argv[2]))
