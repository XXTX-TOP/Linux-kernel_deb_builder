"""Bracket slowdowns between verified project releases on a single native runner."""
import csv
import hashlib
import json
import os
import re
import statistics
import subprocess
from pathlib import Path


def lineage(rows, baseline, candidate):
    def version(tag):
        match = re.fullmatch(r'kernel-v([0-9]+\.[0-9]+(?:\.[0-9]+)?)-r([1-9][0-9]*)', tag)
        if not match:
            raise ValueError('Expected signed kernel release tags')
        return tuple(int(x) for x in (match[1]+'.0').split('.')[:3]), int(match[2])
    low, high = version(baseline), version(candidate)
    if high <= low:
        raise ValueError('Candidate must follow the baseline')
    tags = sorted({r['tag_name'] for r in rows if not r['draft'] and not r['prerelease'] and
                   re.fullmatch(r'kernel-v[0-9.]+-r[0-9]+',r['tag_name']) and low <= version(r['tag_name']) <= high},key=version)
    if not tags or (tags[0],tags[-1]) != (baseline,candidate):
        raise ValueError('Both endpoints must be public project releases')
    return tags


def bracket(tags, measure):
    low, high = 0, len(tags)-1
    if not measure(tags[high]):
        return dict(outcome='no-threshold-crossing',baseline=tags[0],candidate=tags[-1])
    while high-low>1:
        mid=(low+high)//2
        if measure(tags[mid]):
            high=mid
        else:
            low=mid
    return dict(outcome='release-interval',last_below=tags[low],first_above=tags[high])


def main():
    arch,metric=os.environ['ARCH'],os.environ['METRIC']
    limit=float(os.environ['THRESHOLD'])
    if arch not in ('amd64','arm64') or metric not in ('boot_ns','getpid_ns','pipe_ns') or not 1<=limit<=100:
        raise ValueError('Unsupported benchmark configuration')
    repo=os.environ['GITHUB_REPOSITORY']
    rows=json.loads(subprocess.check_output(['gh','api','--paginate','--slurp',f'repos/{repo}/releases?per_page=100']))
    tags=lineage([r for page in rows for r in page],os.environ['BASELINE'],os.environ['CANDIDATE'])
    result=Path('bisect-report')
    result.mkdir()
    def materialize(tag):
        work=Path(os.environ['RUNNER_TEMP'])/tag
        if not work.exists():
            subprocess.run(['bash','scripts/bench-fetch.sh',tag,arch,work,'generic'],check=True)
        return work
    baseline=materialize(tags[0])
    with (baseline/'kernel').open('rb') as file:
        original=hashlib.file_digest(file,'sha256').hexdigest()
    records=[]
    def measure(tag):
        candidate=materialize(tag)
        with (candidate/'kernel').open('rb') as file:
            kernel=hashlib.file_digest(file,'sha256').hexdigest()
        if kernel==original:
            records.append(dict(tag=tag,sha256=kernel,change_pct=0,reason='identical verified kernel bytes'))
            return False
        out=result/tag
        subprocess.run(['bash','scripts/bench-run.sh',arch,baseline,candidate,out,'release-revisions'],check=True)
        with (out/'samples.csv').open() as stream:
            samples=[r for r in csv.DictReader(stream) if int(r['sample'])>0]
        paired=[statistics.median(int(r[metric]) for r in samples if r['variant']==name) for name in ('baseline','candidate')]
        delta=round((paired[1]/paired[0]-1)*100,3)
        records.append(dict(tag=tag,sha256=kernel,median_ns=paired,change_pct=delta))
        return delta>=limit
    summary=bracket(tags,measure)
    summary.update(arch=arch,metric=metric,threshold_percent=limit,release_order=tags,observations=records)
    (result/'bisect.json').write_text(json.dumps(summary,indent=2)+'\n')
    with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a') as out:
        print('### Signed release regression check\n\n    '+json.dumps(summary),file=out)


if __name__=='__main__':
    main()
