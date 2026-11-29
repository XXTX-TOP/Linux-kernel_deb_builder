"""Compare the trigger time with the beginning of the last published data collection."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen


def instant(text):
    value = datetime.fromisoformat(text.replace('Z', '+00:00'))
    if value.tzinfo is None:
        raise ValueError('Expected a timezone')
    return value


def covers(record, repository, head, event, now):
    try:
        return (record['repository'] == repository and record['commit'] == head and
                instant(event) <= instant(record['collection_started_at']) <= now)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['check', 'stamp'])
    args = parser.parse_args()
    repository = os.environ['GITHUB_REPOSITORY']
    owner, name = repository.split('/')
    if not re.fullmatch('[a-zA-Z0-9-]+', owner) or not re.fullmatch('[a-zA-Z0-9_.-]+', name):
        raise ValueError('Malformed repository')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    now = datetime.now(timezone.utc)
    if args.operation == 'stamp':
        path = Path('web/dist/api/v1/deployment.json')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(repository=repository, commit=head, run_id=int(os.environ['GITHUB_RUN_ID']),
                                        collection_started_at=now.isoformat()))+'\n')
        return
    covered = False
    if os.environ['GITHUB_EVENT_NAME'] == 'workflow_run':
        url = f'https://{owner.lower()}.github.io/{name}/api/v1/deployment.json'
        try:
            with urlopen(url, timeout=5) as response:
                record = json.loads(response.read(8192))
            covered = covers(record, repository, head, os.environ.get('EVENT_COMPLETED_AT', ''), now)
        except (OSError, ValueError):
            pass
    print('The public snapshot already covers this completion' if covered else 'Collect a fresh public snapshot')
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        print('refresh='+str(not covered).lower(), file=output)


if __name__ == '__main__':
    main()
