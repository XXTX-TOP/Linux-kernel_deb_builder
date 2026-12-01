"""Preserve bounded, digest-verified build evidence before GitHub expires its original."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from github_api import REPOSITORY, download_artifact, repo
from provenance import asset

MAX_BYTES = 2 * 1024 * 1024
LIMIT = 12
REPORTS = {
    'build.yml': re.compile(r'provenance-(amd64|arm64)-[a-z0-9-]+-[0-9]+-[0-9]+'),
    'openwrt-release.yml': re.compile(r'sysupgrade-test'),
    'regression-bisect.yml': re.compile(r'regression-[0-9]+-[0-9]+'),
    'resource-benchmark.yml': re.compile(r'lab-report-resources-[a-z0-9-]+'),
}


class OutsideRetentionScope(ValueError):
    """A valid original upload that the retention policy does not archive."""


def due(row, cutoff):
    return (not row['expired'] and 0 < row['size_in_bytes'] <= MAX_BYTES
            and datetime.fromisoformat(row['expires_at'].replace('Z', '+00:00')) <= cutoff
            and any(pattern.fullmatch(row['name']) for pattern in REPORTS.values()))


def origin(row, run, repository):
    branch = repository['default_branch']
    workflow = run['path'].removeprefix('.github/workflows/')
    pattern = REPORTS.get(workflow)
    if (not run['path'].startswith('.github/workflows/') or not pattern or not pattern.fullmatch(row['name']) or
        run['repository']['id'] != repository['id'] or run['head_repository']['id'] != repository['id'] or
        run['head_branch'] != branch or row['workflow_run']['head_branch'] != branch or
        run['event'] not in {'push', 'schedule', 'workflow_dispatch'} or run['conclusion'] != 'success' or
        not 0 < row['size_in_bytes'] <= MAX_BYTES or not re.fullmatch('[a-f0-9]{40}', run['head_sha'])):
        raise OutsideRetentionScope('Artifact is outside the signed-build evidence retention scope')
    identity = asset(row, run['id'], run['head_sha'], row['digest'], row['id'], repository['id'])
    return dict(**identity, run_id=run['id'], commit=run['head_sha'], workflow=workflow, expires_at=row['expires_at'])


def preserve(identity, out):
    path = out / (str(identity['id']) + '.zip')
    with path.open('xb') as f:
        download_artifact(f'repos/{REPOSITORY}/actions/artifacts/{identity["id"]}/zip', f, timeout=90)
    if path.stat().st_size != identity['size'] or 'sha256:'+hashlib.sha256(path.read_bytes()).hexdigest() != identity['digest']:
        path.unlink()
        raise ValueError('Downloaded artifact size or SHA-256 differs from the original upload')
    return dict(**identity, file=path.name)


def candidates(artifact_id, cutoff):
    if artifact_id:
        rows = [repo('/actions/artifacts/'+str(artifact_id))]
    else:
        rows = []
        page = 1
        while True:
            batch = repo(f'/actions/artifacts?per_page=100&page={page}')['artifacts']
            rows.extend(row for row in batch if due(row, cutoff))
            if len(batch) < 100:
                break
            page += 1
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-id', type=int)
    parser.add_argument('--audit', action='store_true', help='Record metadata for an identified out-of-scope upload')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.artifact_id is not None and args.artifact_id < 1:
        parser.error('Expected a positive artifact ID')
    if args.audit and args.artifact_id is None:
        parser.error('--audit requires --artifact-id')
    project = repo('')
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=7)
    args.output.mkdir()
    rows = candidates(args.artifact_id, cutoff)
    records, skipped = [], []
    for row in sorted(rows, key=lambda item: (item['expires_at'], item['id'])):
        if args.artifact_id is not None and (row['id'] != args.artifact_id or row['expired']):
            raise ValueError('Requested artifact ID is no longer available')
        run = repo('/actions/runs/'+str(row['workflow_run']['id']))
        try:
            identity = origin(row, run, project)
        except OutsideRetentionScope as error:
            if args.artifact_id and not args.audit:
                raise
            skipped.append(dict(id=row['id'], name=row['name'], digest=row['digest'], run_id=run['id'],
                                commit=run['head_sha'], expires_at=row['expires_at'], reason=str(error)))
            continue
        records.append(preserve(identity, args.output))
        if len(records) >= LIMIT:
            break
    receipt = dict(generated_at=now.isoformat(), cutoff=cutoff.isoformat(), repository=project['full_name'],
                   candidates=len(rows), limit=LIMIT, preserved=records, skipped=skipped)
    (args.output/'retention.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(f'Preserved {len(records)} evidence archive(s), inspected {len(records)+len(skipped)} candidate(s)')


if __name__ == '__main__':
    main()
