"""Measure a stated window of GitHub Actions runs, jobs and live artifact storage."""
import argparse
import collections
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from github_api import repo
from store import Queue
from recovery_metrics import summarize


def when(stamp):
    return datetime.fromisoformat(stamp.replace('Z', '+00:00'))


def family(path):
    name = path.rsplit('/',1)[-1]
    if name.startswith(('openwrt','immortalwrt')):
        return 'OpenWrt'
    if name.startswith(('xolt','toolchains')):
        return 'XOLT'
    if name in ('build.yml','cross-kernel.yml','build-request.yml','maintenance.yml'):
        return 'Kernel'
    if name in ('benchmark.yml','build-benchmark.yml','resource-benchmark.yml','reproducibility.yml'):
        return 'Performance'
    if name in ('pages.yml','formats-release.yml','verify-public.yml','apt-mirrors.yml','formats-public.yml','release-audit.yml'):
        return 'Distribution'
    if name.startswith(('distro','vendor','kernel-','grub','ecosystems','boot-','distribution-packages')):
        return 'Validation'
    return 'Platform'


def metrics(rows):
    workflows = collections.defaultdict(lambda: dict(runs=0,completed=0,success=0,failed=0,runner_seconds=0))
    total = dict(runs=len(rows),completed=0,success=0,failed=0,runner_seconds=0)
    waits, spans, recovered = [], [], []
    for run in rows:
        key = run['path']
        group = workflows[key]
        group['runs'] += 1
        for scope in (group, total):
            if run['status'] == 'completed':
                scope['completed'] += 1
                scope['success'] += run['conclusion']=='success'
                scope['failed'] += run['conclusion'] in ('timed_out','failure','startup_failure')
        jobs = [j for j in run['jobs'] if j.get('runner_id') and j['started_at'] and j['conclusion']!='skipped']
        if jobs:
            begin = min(when(j['started_at']) for j in jobs)
            if run['run_attempt']==1:
                waits.append(max(0,(begin-when(run['created_at'])).total_seconds()))
            completed = [j for j in jobs if j['status']=='completed' and j['completed_at']]
            cpu = sum(max(0,(when(j['completed_at'])-when(j['started_at'])).total_seconds()) for j in completed)
            group['runner_seconds'] += int(cpu)
            total['runner_seconds'] += int(cpu)
            if run['status']=='completed' and completed:
                finish = max(when(j['completed_at']) for j in completed)
                spans.append(max(0,(finish-begin).total_seconds()))
        if run.get('previous_conclusion') in ('failure','timed_out') and run['status']=='completed':
            recovered.append(run['conclusion']=='success')
    return dict(**total,average_first_runner_wait_seconds=round(mean(waits),1) if waits else None,
                average_execution_seconds=round(mean(spans),1) if spans else None,wait_samples=len(waits),
                duration_samples=len(spans),retry_success=sum(recovered),retry_samples=len(recovered),
                workflows=[dict(path=path,family=family(path),**v) for path,v in
                           sorted(workflows.items(),key=lambda item:-item[1]['runner_seconds'])])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    context=repo('')
    runs=repo('/actions/runs?branch='+context['default_branch']+'&per_page=60')['workflow_runs']
    runs=[r for r in runs if r.get('head_repository') and r['head_repository']['id']==context['id']]
    def enrich(r):
        jobs=repo(f"/actions/runs/{r['id']}/attempts/{r['run_attempt']}/jobs?per_page=100")
        if jobs['total_count'] > len(jobs['jobs']):
            for i in range(2, (jobs['total_count']+99)//100+1):
                jobs['jobs'] += repo(f"/actions/runs/{r['id']}/attempts/{r['run_attempt']}/jobs?per_page=100&page={i}")['jobs']
        r['jobs']=jobs['jobs']
        if r['run_attempt']>1:
            r['previous_conclusion']=repo(f"/actions/runs/{r['id']}/attempts/{r['run_attempt']-1}")['conclusion']
        return r
    with ThreadPoolExecutor(max_workers=5) as pool:
        report=metrics(list(pool.map(enrich,runs)))
    # Use GitHub's live artifact inventory, including older runs outside the timing window.
    page=1
    bytes_live, count, expiring=0, 0, 0
    retry_receipts=[]
    now=datetime.now(timezone.utc)
    while True:
        batch=repo(f'/actions/artifacts?per_page=100&page={page}')['artifacts']
        for a in batch:
            if not a['expired']:
                if a['name'].startswith('xao-auto-retry-'):
                    retry_receipts.append(a)
                count+=1
                bytes_live+=a['size_in_bytes']
                expiring+=(when(a['expires_at'])-now).total_seconds()<7*86400
        if len(batch)<100:
            break
        page+=1
    report['automatic_recovery']=summarize(retry_receipts,context)
    state=Queue().rows
    report.update(schema_version=1,generated_at=now.isoformat(),repository=context['full_name'],
                  source='https://github.com/'+context['full_name']+'/actions/runs/'+os.environ['GITHUB_RUN_ID'],
                  window_start=min((r['created_at'] for r in runs),default=None),live_artifacts=count,
                  artifact_bytes=bytes_live,expiring_7days=expiring,cache=repo('/actions/cache/usage'),
                  requests=len(state),duplicate_requests=sum(r.get('duplicate_count',0) for r in state.values()),
                  queue=[{k:r.get(k) for k in ('key','event','priority','status','url','conclusion','created_at')} for r in
                         sorted(state.values(),key=lambda r:r['created_at'],reverse=True)[:30]])
    args.output.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
