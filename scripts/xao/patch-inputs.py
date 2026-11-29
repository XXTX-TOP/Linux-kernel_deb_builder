"""Read proposed kernel patches as data from the selected PR or trusted workspace."""
import argparse
import base64
import json
import re
import subprocess
from pathlib import Path

PATCH = re.compile(r'patch\.d/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\.patch')
MAX = 256*1024


def write(out, name, data):
    if not PATCH.fullmatch(name) or not 0<len(data)<=MAX or b'\0' in data:
        raise ValueError('Unsupported patch file or size')
    target=out/Path(name).name
    if target.exists():
        raise ValueError('Duplicate patch name')
    target.write_bytes(data)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository')
    p.add_argument('out',type=Path)
    p.add_argument('--pr', type=int)
    p.add_argument('--fixture',action='store_true')
    args=p.parse_args()
    args.out.mkdir()
    if args.pr:
        if not 0<args.pr or not re.fullmatch(r'[\w-]+/[\w.-]+',args.repository):
            raise ValueError('Invalid PR reference')
        base='repos/'+args.repository
        files=json.loads(subprocess.check_output(['gh','api','--paginate','--slurp',f'{base}/pulls/{args.pr}/files?per_page=100']))
        selected=[r for page in files for r in page if PATCH.fullmatch(r['filename']) and r['status']!='removed']
        if len(selected)>10:
            raise ValueError('Too many patch files')
        for row in selected:
            if not re.fullmatch(r'[a-f0-9]{40}',row['sha']):
                raise ValueError('Invalid source blob')
            blob=json.loads(subprocess.check_output(['gh','api',base+'/git/blobs/'+row['sha']]))
            if blob['sha']!=row['sha'] or not 0<blob['size']<=MAX or blob['encoding']!='base64':
                raise ValueError('Invalid Git blob')
            write(args.out,row['filename'],base64.b64decode(blob['content']))
    elif args.fixture:
        write(args.out,'patch.d/fixture.patch',Path('tests/fixtures/kernel-doc-example.patch').read_bytes())
    else:
        paths=sorted(Path('patch.d').glob('*.patch'))
        if len(paths)>10:
            raise ValueError('Too many patch files')
        for file in paths:
            if file.is_symlink():
                raise ValueError('Expected tracked regular patch files')
            write(args.out,str(file),file.read_bytes())


if __name__=='__main__':
    main()
