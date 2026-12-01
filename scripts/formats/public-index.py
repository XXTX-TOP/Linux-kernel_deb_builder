"""Publish signed package-manager metadata on Pages with payloads on Releases."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath


def extract(source, out):
    # Only static native metadata may enter the published tree.
    rpm_file = r'rpm/(?:amd64|arm64)/repodata/(?:repomd\.xml(?:\.asc)?|[a-f0-9]{64}-[A-Za-z0-9_.+-]+)'
    arch_file = r'pacman/x86_64/xxtx\.(?:db|files)(?:\.tar\.gz)?(?:\.sig)?'
    total = 0
    names = set()
    with tarfile.open(source, 'r:gz') as archive:
        for item in archive:
            name = PurePosixPath(item.name).as_posix()
            if item.isdir():
                continue
            if (not item.isfile() or not re.fullmatch(f'(?:{rpm_file}|{arch_file})', name)
                    or name in names or item.size > 16*1024**2):
                raise ValueError('Invalid repository metadata member')
            total += item.size
            if len(names) >= 128 or total > 64*1024**2:
                raise ValueError('Repository metadata limit exceeded')
            names.add(name)
            path = out / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as target:
                shutil.copyfileobj(archive.extractfile(item), target)


def checked_digests(stage, files):
    sums = {}
    for line in (stage/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([a-zA-Z0-9_.+~-]+)',line)
        if not m or m[2] in sums:
            raise ValueError('Ambiguous or invalid checksums')
        sums[m[2]]=m[1]
    for n in files[2:]:
        if hashlib.sha256((stage/n).read_bytes()).hexdigest() != sums[n]:
            raise ValueError('Public index checksum mismatch')
    return sums


def generate(repository, output):
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Invalid repository name')
    owner, project = repository.split('/')
    pages_url = f'https://{owner.lower()}.github.io/{project}'
    api = f'repos/{repository}/releases?per_page=100'
    pages = json.loads(subprocess.check_output(['gh','api','--paginate','--slurp',api]))
    result = []
    with tempfile.TemporaryDirectory() as tmp:
        key = Path(tmp)/'project.gpg'
        subprocess.run(['gpg','--batch','--dearmor','-o',key,'keys/release.asc'],check=True)
        for row in (r for page in pages for r in page):
            tag = row['tag_name']
            if row['draft'] or row['prerelease'] or not re.fullmatch(r'formats-v\d+\.\d+(?:\.\d+)?-r[1-9]\d*', tag):
                continue
            stage = Path(tmp)/tag
            files = ['SHA256SUMS','SHA256SUMS.sig','formats.json','repository-metadata.tar.gz']
            stage.mkdir()
            patterns = [arg for n in files for arg in ('-p',n)]
            subprocess.run(['gh','release','download',tag,'--repo',repository,'-D',stage,*patterns],check=True)
            subprocess.run(['gpgv','--keyring',key,stage/'SHA256SUMS.sig',stage/'SHA256SUMS'],check=True)
            sums = checked_digests(stage, files)
            info=json.loads((stage/'formats.json').read_text())
            if info['tag'] != tag or not tag.startswith('formats-v'+info['version']+'-r'):
                raise ValueError('Format tag identity mismatch')
            dest=output/'repos'/tag
            dest.mkdir(parents=True,exist_ok=True)
            # Older Pages workflow revisions may call the exporter twice.
            unpacked = stage/'unpacked'
            extract(stage/'repository-metadata.tar.gz', unpacked)
            shutil.copytree(unpacked, dest, dirs_exist_ok=True)
            for signed in [dest/'rpm'/a/'repodata/repomd.xml' for a in ('amd64','arm64')]+[dest/'pacman/x86_64/xxtx.db']:
                ext='.asc' if signed.suffix=='.xml' else '.sig'
                subprocess.run(['gpgv','--keyring',key,str(signed)+ext,signed],check=True)
            base=f'https://github.com/{repository}/releases/download/{tag}'
            key_url=base+'/release.asc'
            for arch in ('amd64','arm64'):
                config=f'[xxtx-{arch}]\nname=XXTX Linux kernel ({arch})\nbaseurl={pages_url}/repos/{tag}/rpm/{arch}/\nenabled=1\ngpgcheck=1\nrepo_gpgcheck=1\ngpgkey={key_url}\n'
                (dest/f'xxtx-{arch}.repo').write_text(config)
            (dest/'pacman.conf').write_text(f'[xxtx]\nSigLevel = Required DatabaseRequired\nServer = {pages_url}/repos/{tag}/pacman/$arch\nServer = {base}\n')
            result.append(dict(tag=tag,version=info['version'], evidence=info['evidence'], base=base,
                metadata=f'{pages_url}/repos/{tag}',published_at=row['published_at'],
                packages=[dict(name=n,sha256=sums[n],url=base+'/'+n) for n in sorted(sums) if n.endswith(('.rpm','.tar.zst'))]))
    path=output/'api/v1/formats.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps({'schema_version':1,'items':sorted(result,key=lambda x:x['published_at'],reverse=True)},separators=(',',':'))+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository')
    p.add_argument('output',type=Path)
    args=p.parse_args()
    generate(args.repository,args.output)
