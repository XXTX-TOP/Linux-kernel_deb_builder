"""Resolve trusted inputs, enqueue requests and dispatch bounded GitHub-hosted work."""
import hashlib
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from github_api import REPOSITORY, repo
from store import Queue

EVENTS = {
    'kernel-upstream-updated', 'kernel-build-completed', 'kernel-regression-detected', 'toolchain-updated',
    'openwrt-updated', 'security-advisory-published', 'release-verified', 'artifact-expiring',
    'custom-kernel', 'historical-kernel', 'immortalwrt-updated', 'cross-validation', 'toolchain-benchmark',
}
TAGS = r'kernel-v[0-9]+\.[0-9]+(?:\.[0-9]+)?-r[1-9][0-9]*'
def timestamp():
    return datetime.now(timezone.utc).isoformat()


def upstream(channel, extra=None):
    selectors = {'stable': [], 'mainline': [], 'longterm': ['--lts-series', extra] if extra else [],
                 'exact': ['--version', extra]}
    args = selectors[channel]
    version, _ = subprocess.check_output(['python3', 'get-newest-version.py', channel, *args], text=True).strip().split('\t')
    return version


def allow(payload, *fields):
    if not isinstance(payload, dict) or payload.keys() - set(fields):
        raise ValueError('Unexpected event fields')


def number(value):
    if isinstance(value, bool) or not re.fullmatch(r'[1-9][0-9]{0,18}', str(value)):
        raise ValueError('Invalid run or artifact ID')
    return int(value)


def verified_run(value, context, workflows):
    rid = number(value)
    run = repo(f'/actions/runs/{rid}')
    if (run['id'] != rid or run['repository']['id'] != context['id'] or
        run['head_repository']['id'] != context['id'] or run['head_branch'] != context['default_branch'] or
        run['path'] not in ['.github/workflows/' + w for w in workflows] or
        run['event'] not in ('push','workflow_dispatch','schedule') or run['conclusion'] != 'success'):
        raise ValueError('Expected a successful trusted build from the default branch')
    return run


def published(tag):
    if not isinstance(tag, str) or not re.fullmatch(TAGS, tag):
        raise ValueError('Invalid kernel release tag')
    rel = repo('/releases/tags/' + tag)
    files = {a['name'] for a in rel['assets'] if a['state'] == 'uploaded'}
    if rel['draft'] or rel['prerelease'] or rel['tag_name'] != tag or not {'SHA256SUMS', 'SHA256SUMS.sig', 'InRelease'} <= files:
        raise ValueError('Expected a public signed kernel release')
    return tag


def upstream_kernel(payload):
    allow(payload, 'channel', 'series')
    channel = payload.get('channel', 'stable')
    if channel not in ('stable','longterm','mainline'):
        raise ValueError('Unsupported automatic kernel channel')
    series = payload.get('series')
    if series and (channel != 'longterm' or not re.fullmatch(r'[0-9]+\.[0-9]+', series)):
        raise ValueError('Invalid LTS series')
    version = upstream(channel, series)
    if channel == 'stable':
        plan = json.loads(subprocess.check_output(['python3','scripts/plan-builds.py',version,'all','--incremental']))
        if not plan['include']:
            return None
    inputs = dict(channel=channel, architecture='all', publish=channel=='stable', boot_test=True)
    if channel == 'stable':
        inputs['version'] = version
    if series:
        inputs['lts_series'] = series
    return 'build.yml', inputs, {'stable':1,'longterm':2,'mainline':4}[channel], 4 if channel == 'stable' else 2, version


def exact_kernel(event, payload):
    allow(payload, 'version','architecture','profile')
    arch, profile = payload.get('architecture','all'), payload.get('profile','generic')
    if arch not in ('all','amd64','arm64') or profile not in ('generic','balanced','minimal'):
        raise ValueError('Invalid architecture or profile')
    version = upstream('exact', payload['version'])
    publish = event == 'historical-kernel' and arch == 'all' and profile == 'generic'
    inputs = dict(channel='exact', version=version, architecture=arch, profile=profile, boot_test=True, publish=publish)
    return 'build.yml', inputs, 3 if event == 'custom-kernel' else 7, 4 if publish else (2 if arch == 'all' else 1), version


def distribution(payload, context):
    allow(payload,'run_id','profile','tag')
    source = verified_run(payload['run_id'], context, ['build.yml'])
    profile = payload.get('profile','generic')
    if profile not in ('generic','balanced','minimal'):
        raise ValueError('Invalid profile')
    ref = 'run:'+str(source['id'])
    if 'tag' in payload:
        tag = published(payload['tag'])
        if (profile != 'generic' or tag.rsplit('-r', 1)[1] != str(source['run_number'])
                or repo('/commits/'+tag)['sha'] != source['head_sha']):
            raise ValueError('Release tag does not identify this generic kernel producer')
        ref = tag
    return 'distribution-packages.yml', dict(source_ref=ref,distribution='all',architecture='all',profile=profile), 3, 3, source['head_sha']


def regression(payload):
    allow(payload,'baseline','candidate','arch')
    tags = [published(payload[k]) for k in ('baseline','candidate')]
    arch = payload.get('arch','amd64')
    if tags[0] == tags[1] or arch not in ('amd64','arm64'):
        raise ValueError('Need two distinct signed releases and a native architecture')
    return 'regression-bisect.yml', dict(baseline=tags[0],candidate=tags[1],arch=arch,metric='boot_ns',threshold='10'), 5, 1, tags[1]


def verify_release(payload):
    allow(payload,'tag')
    tag = published(payload['tag'])
    return 'verify-public.yml', dict(tag=tag), 1, 4, tag


def security_advisory(payload):
    allow(payload,'ghsa')
    if not re.fullmatch(r'GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}', payload['ghsa']):
        raise ValueError('Invalid advisory ID')
    info = repo('/security-advisories/' + payload['ghsa'])
    if info['state'] != 'published' or info['ghsa_id'] != payload['ghsa']:
        raise ValueError('Advisory must be public and belong to this repository')
    return 'kernel-security.yml', dict(version=upstream('stable'),suite='static'), 0, 1, info['ghsa_id']


def openwrt(payload):
    allow(payload,'version','target')
    version, target = payload.get('version','25.12.6'), payload.get('target','x86/64')
    if version not in ('25.12.6','24.10.8') or target not in ('x86/64','armsr/armv8'):
        raise ValueError('Unsupported OpenWrt release or virtual device')
    return 'openwrt-build.yml', dict(version=version,target=target,device='generic',edition='virtual',mode='imagebuilder',reuse=True), 3, 1, version


def retest_toolchain(payload):
    from toolchain_event import receipt, resolve
    allow(payload, 'run_id', 'architecture', 'component')
    rid = str(number(payload['run_id']))
    arch, component = payload.get('architecture', 'all'), payload.get('component', 'all')
    rows = resolve(rid, arch, component)
    version = upstream('stable')
    inputs = dict(producer_run=rid, producer_attempt=str(rows[0]['attempt']), producer_evidence=receipt(rows), version=version,
                  architecture=arch, component=component)
    evidence = ','.join(f"{row['artifact_id']}@{row['artifact_digest']}" for row in rows)
    return 'toolchain-retest.yml', inputs, 5, min(2, len(rows)), evidence


def expiring_artifact(payload):
    allow(payload,'artifact_id')
    artifact = repo('/actions/artifacts/'+str(number(payload['artifact_id'])))
    if artifact['expired'] or artifact['id'] != number(payload['artifact_id']):
        raise ValueError('Artifact is unavailable')
    return 'actions-inventory.yml', dict(artifact_id=str(artifact['id'])), 7, 1, artifact['digest']


def task(event, payload, context):
    """Return the workflow, inputs, priority, runner slots and producer identity."""
    if event not in EVENTS:
        raise ValueError('Unknown event type')
    handlers = {
        'kernel-upstream-updated': upstream_kernel,
        'kernel-regression-detected': regression,
        'release-verified': verify_release,
        'security-advisory-published': security_advisory,
        'openwrt-updated': openwrt,
        'toolchain-updated': retest_toolchain,
        'artifact-expiring': expiring_artifact,
    }
    if event in handlers:
        return handlers[event](payload)
    if event in ('custom-kernel', 'historical-kernel'):
        return exact_kernel(event, payload)
    if event == 'kernel-build-completed':
        return distribution(payload, context)
    allow(payload)
    if event == 'immortalwrt-updated':
        return 'immortalwrt.yml', dict(mode='all', device='generic'), 3, 2, 'configured-release'
    if event == 'toolchain-benchmark':
        return 'xolt-environment.yml', dict(version=upstream('stable'), profile='minimal', architecture='all',
                                            suite='all', repetitions='3'), 6, 2, 'T09-T16'
    return 'cross-kernel.yml', dict(version=upstream('stable'), architecture='all', hardware='generic'), 3, 2, 'cross'


def request_key(workflow, inputs, identity, recipe):
    return hashlib.sha256(json.dumps([workflow, inputs, identity, recipe], sort_keys=True).encode()).hexdigest()[:28]


def stable_request_key(rows, base, head, now=None):
    """Coalesce active work. Retry missing deliveries after a new head or a cooled-down failure."""
    related = [row for row in rows.values() if row.get('base_key', row['key']) == base]
    if not related:
        return base
    for row in related:
        if row['status'] != 'completed':
            return row['key']
    same = [row for row in related if head in (row.get('run_commit'), row.get('requested_commit'))]
    key = f'{base}/{head}'
    if same:
        last = max(same, key=lambda row: row.get('completed_at') or row.get('attempted_at', ''))
        attempted = last.get('completed_at') or last.get('attempted_at')
        if (len(same) >= 3 or last.get('conclusion') not in ('failure', 'timed_out', 'cancelled')
            or not attempted or (now or datetime.now(timezone.utc)) - datetime.fromisoformat(attempted) < timedelta(hours=6)):
            return last['key']
        key += f'/{len(same)}'
    return hashlib.sha256(key.encode()).hexdigest()[:28]


def recipe_paths(workflow):
    """Hash the inputs that can affect the destination job, independent of other queue traffic."""
    common = ['.github/workflows/' + workflow]
    if workflow == 'actions-inventory.yml':
        return common + ['scripts/xao/retention.py', 'scripts/xao/provenance.py', 'scripts/xao/github_api.py']
    if workflow == 'build.yml':
        import runpy
        plan = runpy.run_path('scripts/plan-builds.py')
        paths = [*common, *plan['COMMON'], *plan['CONFIGS'].values(), *plan['DISTRIBUTION']]
        # ls-tree takes literal paths. Expand the planner's pathspecs against the checked-out index first.
        tracked = subprocess.check_output(['git', 'ls-files', '-z', '--with-tree=HEAD', '--', *paths])
        return [os.fsdecode(path) for path in tracked.split(b'\0') if path]
    if workflow == 'verify-public.yml':
        return common + ['scripts/public-apt.py', 'packaging', 'keys/release.asc', 'src/kernel_builder']
    if workflow == 'kernel-security.yml':
        return common + ['scripts/diagnostics', 'scripts/verified-source.sh', 'get-newest-version.py', 'src', 'keys']
    roots = {
        'openwrt-build.yml': ['openwrt'],
        'immortalwrt.yml': ['immortalwrt', 'openwrt'],
        'xolt-compare.yml': ['toolchains'],
        'toolchain-retest.yml': ['toolchains', 'build_action.sh'],
        'xolt-environment.yml': ['toolchains'],
        'distribution-packages.yml': [],
        'cross-kernel.yml': [],
        'regression-bisect.yml': [],
    }
    # These jobs call shared shell/Python tooling for source, config, validation and packaging.
    return common + roots[workflow] + ['scripts', 'packaging', 'configs', 'config-x', 'config',
                                      'src', 'keys', '.github/actions', 'get-newest-version.py', 'config_setup.sh']


def capacity(reservations=()):
    listing = repo('/actions/runs?status=in_progress&per_page=100')
    if listing['total_count'] > len(listing['workflow_runs']):
        return 0
    def busy(run):
        jobs = repo(f"/actions/runs/{run['id']}/jobs?per_page=100")
        if jobs['total_count'] > len(jobs['jobs']):
            return run['id'], 100
        return run['id'], sum(j['status'] == 'in_progress' for j in jobs['jobs'])
    with ThreadPoolExecutor(max_workers=5) as pool:
        active = dict(pool.map(busy, listing['workflow_runs']))
    future = sum(max(0, row['slots'] - active.get(row.get('run_id'), 0)) for row in reservations)
    return max(0, 14 - sum(active.values()) - future)


def reconcile(row, branch):
    runs = repo(f"/actions/workflows/{row['workflow']}/runs?event=workflow_dispatch&branch={branch}&per_page=100")
    matches = [r for r in runs['workflow_runs'] if r['display_title'].endswith('XAO-'+row['key'])
               and r['actor']['login'] == 'github-actions[bot]' and r['head_branch'] == branch
               and r['head_repository']['full_name'].lower() == REPOSITORY.lower()]
    if len(matches) == 1:
        row.update(status='submitted', run_id=matches[0]['id'], url=matches[0]['html_url'])
        return True
    return False


def dispatch(queue, row, branch):
    row.update(status='dispatching', attempted_at=timestamp())
    queue.save('reserve request ' + row['key'])
    response = repo('/actions/workflows/' + row['workflow'] + '/dispatches',
                    dict(ref=branch, inputs=dict(row['inputs'], xao_key=row['key'])))
    rid = number(response['workflow_run_id'])
    url = f'https://github.com/{REPOSITORY}/actions/runs/{rid}'
    if response['html_url'] != url:
        raise ValueError('Workflow API returned an unexpected repository')
    row.update(status='submitted', run_id=rid, url=url)
    queue.save('record dispatched run ' + str(rid))


def recipe_digest(workflow):
    tree = subprocess.check_output(['git', 'ls-tree', '-r', 'HEAD', '--', *recipe_paths(workflow)])
    return hashlib.sha256(tree).hexdigest()


def enqueue(queue, event, payload, context):
    route = task(event, payload, context)
    if not route:
        return 'already delivered'
    workflow, inputs, priority, slots, identity = route
    recipe = recipe_digest(workflow)
    base = request_key(workflow, inputs, identity, recipe)
    head = os.environ['GITHUB_SHA']
    key = stable_request_key(queue.rows, base, head) if event in ('kernel-upstream-updated', 'historical-kernel') and inputs['publish'] else base
    if key in queue.rows:
        queue.rows[key]['duplicate_count'] = queue.rows[key].get('duplicate_count',0) + 1
        queue.save('coalesce equivalent request')
        return 'duplicate'
    queue.rows[key] = dict(key=key,base_key=base,requested_commit=head,workflow=workflow,inputs=inputs,identity=identity,priority=priority,slots=slots,
                               event=event,status='queued',created_at=timestamp(),recipe=recipe,request_run=os.environ['GITHUB_RUN_ID'])
    queue.save('enqueue ' + key)
    return 'queued'


def main():
    context = repo('')
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', REPOSITORY) or context['default_branch'] != os.environ['GITHUB_REF_NAME']:
        raise ValueError('XAO requires the default branch')
    event = os.environ.get('XAO_EVENT') or 'drain'
    payload = json.loads(os.environ.get('XAO_PAYLOAD') or '{}')
    queue = Queue()
    action = enqueue(queue, event, payload, context) if event != 'drain' else 'drain'
    for row in queue.rows.values():
        if row['status'] == 'dispatching' and reconcile(row, context['default_branch']):
            queue.save('recover dispatch receipt')
        if row['status'] == 'submitted':
            run = repo('/actions/runs/'+str(row['run_id']))
            if run['status'] == 'completed':
                row.update(status='completed', conclusion=run['conclusion'], run_commit=run['head_sha'], completed_at=run.get('updated_at') or timestamp())
                queue.save('record run conclusion')
    queued = sorted((r for r in queue.rows.values() if r['status'] == 'queued'),
                    key=lambda r: (r['priority'], r['created_at']))
    reservations = [r for r in queue.rows.values() if r['status'] in ('submitted', 'dispatching')]
    available = capacity(reservations) if queued else 0
    new_runs = 0
    for row in queued:
        if row['slots'] <= available and new_runs < 2:
            dispatch(queue, row, context['default_branch'])
            available -= row['slots']
            new_runs += 1
    summary = Path(os.environ['GITHUB_STEP_SUMMARY'])
    with summary.open('a') as out:
        print('### XAO · '+action+'\n',file=out)
        for row in sorted(queue.rows.values(),key=lambda r:r['created_at'],reverse=True)[:20]:
            print(f"- P{row['priority']} · {row['event']} · {row['status']} · {row.get('url',row['key'])}",file=out)
    Path('xao-receipt.json').write_text(json.dumps(dict(action=action, requests=queue.rows),indent=2)+'\n')


if __name__ == '__main__':
    main()
