#!/usr/bin/env python3
"""Recover a previously self-tested OCI candidate from the immutable local workflow report."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from center_records import selected_members  # noqa: E402


def api(repo, path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}{path}'], timeout=45))


def identity(report, repo, sha, component, opt, arch, version):
    if (report.get('suite'), report.get('component'), report.get('optimization'), report.get('arch'),
            report.get('version'), report.get('commit')) != ('xolt-source', component, opt, arch, version, sha):
        raise ValueError('Candidate report does not match the requested source configuration')
    if report.get('source_commit', sha) != sha:
        raise ValueError('Use the original candidate-build run')
    prefix = f'ghcr.io/{repo.lower()}-xolt-{component}@'
    image = report.get('image', '')
    if not image.startswith(prefix) or not re.fullmatch('sha256:[a-f0-9]{64}', image[len(prefix):]):
        raise ValueError('Expected the original component image by digest')
    return image


def recover(run_id, component, opt, arch, version):
    repo = os.environ['GITHUB_REPOSITORY']
    meta = api(repo, '')
    run = api(repo, f'/actions/runs/{run_id}')
    sha = run['head_sha']
    if (run['path'] != '.github/workflows/xolt-source.yml' or run['event'] != 'workflow_dispatch' or
            run['id'] != run_id or run['repository']['id'] != meta['id'] or
            run['head_repository']['id'] != meta['id'] or run['head_branch'] != meta['default_branch'] or
            run['run_attempt'] != 1 or run['status'] != 'completed' or not re.fullmatch('[a-f0-9]{40}', sha)):
        raise ValueError('Expected a completed original default-branch XOLT run from this repository')
    if api(repo, f"/compare/{sha}...{os.environ['GITHUB_SHA']}?per_page=1")['status'] not in ('ahead', 'identical'):
        raise ValueError('Original candidate revision is not an ancestor of this validation')
    jobs = api(repo, f'/actions/runs/{run_id}/attempts/1/jobs?per_page=100')['jobs']
    candidate = [j for j in jobs if j['name'] == 'candidate' and j['conclusion'] == 'success']
    if len(candidate) != 1 or not any(s['name'] == 'Build signed upstream sources and test the candidate image'
                                      and s['conclusion'] == 'success' for s in candidate[0]['steps']):
        raise ValueError('The trusted workflow did not build and self-test a candidate')
    name = f'lab-report-xolt-source-{component}-{arch}'
    matches = [a for a in api(repo, f'/actions/runs/{run_id}/artifacts?per_page=100')['artifacts']
               if not a['expired'] and a['name'] == name and a['workflow_run']['id'] == run_id
               and a['workflow_run']['head_sha'] == sha and a['workflow_run']['repository_id'] == meta['id'] and
               a['workflow_run'].get('head_repository_id') == meta['id']]
    if len(matches) != 1 or not 0 < matches[0]['size_in_bytes'] <= 100_000_000:
        raise ValueError('Expected one bounded source validation artifact')
    artifact = matches[0]
    with tempfile.TemporaryDirectory() as tmp:
        blob = Path(tmp) / 'evidence.zip'
        with blob.open('wb') as output:
            subprocess.run(['gh', 'api', f"repos/{repo}/actions/artifacts/{artifact['id']}/zip"],
                           stdout=output, check=True, timeout=240)
        with blob.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if blob.stat().st_size != artifact['size_in_bytes'] or artifact['digest'] != f'sha256:{digest}':
            raise ValueError('GitHub evidence size or SHA-256 does not match')
        report = json.loads(selected_members(blob, {'report.json'})['report.json'])
    return {'image': identity(report, repo, sha, component, opt, arch, version), 'source_commit': sha}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id', type=int)
    for field in ('component', 'opt', 'arch', 'version'):
        parser.add_argument(field)
    a = parser.parse_args()
    for key, value in recover(a.run_id, a.component, a.opt, a.arch, a.version).items():
        print(f'{key}={value}')
