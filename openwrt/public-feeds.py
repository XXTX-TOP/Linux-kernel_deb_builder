"""Mirror versioned, signature-verified SDK feeds as static native package repositories."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(directory, files, version, source_run, repository):
    rows={}
    for line in (directory/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([a-f0-9]{64})  ([a-zA-Z0-9_.+-]+)',line)
        if not m or m[2] in rows:
            raise ValueError('Invalid signed feed inventory')
        rows[m[2]]=m[1]
    if set(files) != rows.keys() | {'feed.json.sig','SHA256SUMS','SHA256SUMS.sig'}:
        raise ValueError('Public files differ from signed inventory')
    for name, checksum in rows.items():
        if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=checksum:
            raise ValueError('Feed file digest mismatch')
    data=json.loads((directory/'feed.json').read_text())
    kind=data['format']
    if ((data['version'],str(data['run_id']),data['repository'],data['target']) != (version,source_run,repository,'x86/64')
        or kind not in ('apk','ipk') or not (set(rows) >= ({'packages.adb','xxtx-feed.pem'} if kind=='apk' else
                                                           {'Packages.gz','Packages.sig','xxtx-feed.pub'}))):
        raise ValueError('Signed feed identity does not match publication tag')
    return kind


def main(repository, site):
    releases=json.loads(subprocess.check_output(['gh','api','--paginate','--slurp',f'repos/{repository}/releases?per_page=100']))
    result=[]
    with tempfile.TemporaryDirectory() as tmp:
        key=Path(tmp)/'release.gpg'
        subprocess.run(['gpg','--batch','--dearmor','-o',key,'keys/release.asc'],check=True)
        for page in releases:
            for row in page:
                tag=row['tag_name']
                m=re.fullmatch(r'openwrt-feed-v([0-9]+\.[0-9]+\.[0-9]+)-r([1-9][0-9]*)',tag)
                if not m or row['draft'] or row['prerelease']:
                    continue
                assets=row['assets']
                if len(assets)>16 or any(a['size']>16*1024**2 or a['state']!='uploaded' or not
                                         re.fullmatch(r'[A-Za-z0-9_.+-]+',a['name']) or a['name'].startswith('.') for a in assets):
                    raise ValueError('Unexpected SDK feed asset')
                folder=site/'openwrt/feeds'/tag
                folder.mkdir(parents=True,exist_ok=True)
                subprocess.run(['gh','release','download',tag,'--repo',repository,'--dir',folder,'--clobber'],check=True)
                for name in ('SHA256SUMS','feed.json'):
                    subprocess.run(['gpgv','--keyring',key,folder/(name+'.sig'),folder/name],check=True)
                kind=verify(folder,[a['name'] for a in assets],m[1],m[2],repository)
                result.append(dict(tag=tag,version=m[1],target='x86/64',format=kind,url=f'openwrt/feeds/{tag}/',release=row['html_url']))
    (site/'api/v1/openwrt-feeds.json').write_text(json.dumps(dict(schema_version=1,items=result))+'\n')


if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]).resolve())
