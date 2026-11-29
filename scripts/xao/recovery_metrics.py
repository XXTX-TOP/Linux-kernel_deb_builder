"""Measure automatic recovery only for receipts produced after a successful retry request."""
import hashlib
import io
import json
import re
import subprocess
import zipfile
from github_api import REPOSITORY, repo


def receipt(row, context):
    name = re.fullmatch(r'xao-auto-retry-([1-9][0-9]*)-([1-9][0-9]*)-([1-9][0-9]*)', row['name'])
    if not name or row['expired'] or not 0 < row['size_in_bytes'] <= 8192:
        return None
    source, doctor, attempt = map(int, name.groups())
    stem = row['workflow_run']
    if (stem['id'] != doctor or stem['head_branch'] != context['default_branch']
            or any(stem[k] != context['id'] for k in ('repository_id', 'head_repository_id'))):
        return None
    original = repo(f'/actions/runs/{doctor}/attempts/{attempt}')
    if (original['path'] != '.github/workflows/actions-doctor.yml' or original['event'] != 'workflow_run'
            or original['head_sha'] != stem['head_sha'] or original['conclusion'] != 'success'):
        return None
    raw = subprocess.check_output(['gh','api',f'repos/{REPOSITORY}/actions/artifacts/{row["id"]}/zip'], timeout=45)
    if (len(raw) != row['size_in_bytes'] or 'sha256:'+hashlib.sha256(raw).hexdigest() != row['digest']):
        raise ValueError('Automatic retry receipt digest mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.namelist() != ['automatic-retry.json'] or archive.infolist()[0].file_size > 8192:
            raise ValueError('Malformed automatic retry receipt')
        data = json.loads(archive.read('automatic-retry.json'))
    if (data['source_run_id'] != source or data['doctor_run_id'] != doctor or data['failed_attempt'] != 1
            or not re.fullmatch(r'[a-f0-9]{40}', data['commit'])):
        raise ValueError('Mismatched retry receipt identity')
    return data


def outcome(data, source, attempt):
    if (source['id'] != data['source_run_id'] or source['head_sha'] != data['commit']
            or source['path'] != data['workflow']):
        raise ValueError('Different retry source run')
    if (attempt is None or attempt['status'] != 'completed' or
            (attempt.get('triggering_actor') or {}).get('login') != 'github-actions[bot]'):
        return 'unresolved'
    if (attempt['id'] != source['id'] or attempt['head_sha'] != source['head_sha']
            or attempt['run_attempt'] != data['failed_attempt']+1):
        raise ValueError('Different retry attempt')
    return 'recovered' if attempt['conclusion'] == 'success' else 'failed'


def summarize(rows, context):
    counts = dict(recovered=0, failed=0, unresolved=0)
    seen = set()
    for row in sorted(rows, key=lambda item:item['id'], reverse=True)[:50]:
        data = receipt(row, context)
        if not data or data['source_run_id'] in seen:
            continue
        seen.add(data['source_run_id'])
        source = repo('/actions/runs/'+str(data['source_run_id']))
        next_try = data['failed_attempt']+1
        attempt = repo(f"/actions/runs/{source['id']}/attempts/{next_try}") if source['run_attempt'] >= next_try else None
        counts[outcome(data, source, attempt)] += 1
    return counts
