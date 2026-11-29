"""Bounded GitHub API reads and single-attempt mutations for the Actions scheduler."""
import json
import os
import subprocess
import sys
import time

REPOSITORY = os.environ.get('GITHUB_REPOSITORY', '')
API_VERSION = '2026-03-10'


def backoff(headers, status, detail, now, retry):
    limited = (status == 429 or (status == 403 and
               (headers.get('x-ratelimit-remaining') == '0' or 'rate limit' in detail.lower()
                or 'retry-after' in headers)))
    if not limited and status not in (502, 503, 504):
        return None
    delay = 60 * (2 ** retry) if limited else 5 * (2 ** retry)
    after = headers.get('retry-after', '')
    reset = headers.get('x-ratelimit-reset', '')
    if after.isdigit():
        delay = max(1, int(after))
    if headers.get('x-ratelimit-remaining') == '0' and reset.isdigit():
        delay = max(int(after) if after.isdigit() else 1, int(reset) - int(now) + 2)
    return max(1, delay)


def api(path, data=None, *, method=None, wait_budget=420):
    cmd = ['gh', 'api', '-H', 'X-GitHub-Api-Version: ' + API_VERSION]
    if method:
        cmd += ['-X', method]
    if data is not None:
        cmd += ['--input', '-']
    if data is not None or method not in (None, 'GET'):
        result = subprocess.check_output([*cmd, path], input=json.dumps(data) if data is not None else None, text=True)
        return json.loads(result) if result.strip() else None
    if not 0 <= wait_budget <= 3900:
        raise ValueError('GET wait budget must be between 0 and 3900 seconds')
    deadline = time.monotonic()+wait_budget
    for retry in range(4):
        response = subprocess.run([*cmd,'--include',path], capture_output=True, timeout=90)
        header, _, body = response.stdout.replace(b'\r\n', b'\n').partition(b'\n\n')
        if response.returncode == 0:
            return json.loads(body) if body.strip() else None
        lines = header.decode(errors='replace').splitlines()
        first = lines[0].split() if lines else []
        status = int(first[1]) if len(first)>1 and first[1].isdigit() else 0
        fields = {k.lower():v.strip() for line in lines[1:] if ':' in line for k,v in [line.split(':',1)]}
        delay = backoff(fields, status, body[:4000].decode(errors='replace'), time.time(), retry)
        if delay is None or retry == 3 or time.monotonic()+delay > deadline:
            hint = f', retry after {delay}s' if delay is not None else ''
            raise RuntimeError(f'GitHub GET {path} failed with HTTP {status}{hint}')
        print(f'GitHub GET returned HTTP {status}. Waiting {delay}s before retry.', file=sys.stderr, flush=True)
        time.sleep(delay)


def repo(path, data=None, *, method=None, wait_budget=420):
    return api(f'repos/{REPOSITORY}{path}', data, method=method, wait_budget=wait_budget)
