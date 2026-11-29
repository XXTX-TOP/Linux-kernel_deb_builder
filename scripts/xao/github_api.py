"""GitHub REST calls for the default-branch Actions scheduler."""
import json
import os
import subprocess

REPOSITORY = os.environ.get('GITHUB_REPOSITORY', '')
API_VERSION = '2026-03-10'


def api(path, data=None, *, method=None):
    cmd = ['gh', 'api', '-H', 'X-GitHub-Api-Version: ' + API_VERSION]
    if method:
        cmd += ['-X', method]
    if data is not None:
        cmd += ['--input', '-']
    result = subprocess.check_output([*cmd, path], input=json.dumps(data) if data is not None else None, text=True)
    return json.loads(result) if result.strip() else None


def repo(path, data=None, *, method=None):
    return api(f'repos/{REPOSITORY}{path}', data, method=method)
