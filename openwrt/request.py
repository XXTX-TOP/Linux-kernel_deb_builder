"""Convert a fresh repository writer approval into constrained workflow inputs."""
import json
import sys
from pathlib import Path

from build import CATALOG, VERSIONS, selections

FIELDS = ('OpenWrt version', 'Target', 'Device profile', 'Firmware edition', 'Engine', 'Extra features')


def inputs(event, live, permission):
    issue = event['issue']
    if (permission not in ('admin','maintain','write') or event.get('action')!='created'
        or event['comment']['body']!='/openwrt build' or 'pull_request' in issue or 'pull_request' in live
        or (issue['number'],issue['body'],issue['state']) != (live['number'],live['body'],'open')
        or live['state']!='open' or len(live['body'])>4096):
        raise ValueError('The open request must match the one approved by a current repository writer')
    rows=[line.strip() for line in live['body'].splitlines() if line.strip()]
    values=[]
    for label in FIELDS:
        if label == FIELDS[-1] and not rows:
            values.append('')
            break
        if not rows or rows.pop(0) != '### '+label:
            raise ValueError('Missing or unexpected field')
        val=rows.pop(0) if rows else ''
        values.append('' if val=='_No response_' else val)
    version,target,device,edition,mode,features=values
    if rows or version not in VERSIONS or edition not in CATALOG['editions'] or mode not in ('imagebuilder','sdk','full','catalog'):
        raise ValueError('Unsupported request')
    selections(target,device,edition,features)
    return dict(version=version,target=target,device=device,edition=edition,mode=mode,features=features)


if __name__=='__main__':
    event,live=[json.loads(Path(p).read_text()) for p in sys.argv[1:3]]
    print(json.dumps(inputs(event,live,sys.argv[3]),separators=(',',':')))
