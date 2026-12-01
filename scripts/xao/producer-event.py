"""Route official producer completions using a published tag or promoted native image."""
import argparse
import json
import os
from pathlib import Path
import re

from github_api import repo
from schedule import TAGS, number


def public_kernels(releases):
    return [r for r in releases if not r['draft'] and not r['prerelease']
            and r['published_at'] and re.fullmatch(TAGS, r['tag_name'])]


def find_release(run, releases):
    suffix = '-r'+str(number(run['run_number']))
    matches = [r for r in public_kernels(releases) if r['tag_name'].endswith(suffix)]
    if len(matches) != 1:
        raise ValueError('Expected the single public kernel release for this producer revision')
    return matches[0]


def package_set(release):
    pairs = {"amd64": {}, "arm64": {}}
    result = {}
    for asset in release["assets"]:
        name = asset["name"]
        if not name.startswith(("linux-image-", "linux-headers-")) or not name.endswith(".deb"):
            continue
        match = re.fullmatch(r"linux-(image|headers)-([A-Za-z0-9.+~_-]+)_(amd64|arm64)\.deb", name)
        if not match or asset["state"] != "uploaded" or not re.fullmatch(r"sha256:[a-f0-9]{64}", asset.get("digest") or ""):
            raise ValueError("Invalid public native image or header package")
        kind, identity, arch = match.groups()
        if kind in pairs[arch]:
            raise ValueError(f"Duplicated {kind} package for {arch}")
        pairs[arch][kind] = identity
        result[name] = asset["digest"]
    for arch, parts in pairs.items():
        if set(parts) != {"image", "headers"} or parts["image"] != parts["headers"]:
            raise ValueError(f"Expected matching public image and header packages for {arch}")
    return result


def packages_changed(release, releases):
    version, revision = release['tag_name'].rsplit('-r', 1)
    older = [r for r in public_kernels(releases) if r['tag_name'].rsplit('-r', 1)[0] == version
             and int(r['tag_name'].rsplit('-r', 1)[1]) < int(revision)]
    packages = package_set(release)
    if not older:
        return True
    previous = max(older, key=lambda r:int(r['tag_name'].rsplit('-r', 1)[1]))
    return package_set(previous) != packages


def pages(endpoint):
    results = []
    for page in range(1, 101):
        data = repo(f'{endpoint}?per_page=100&page={page}')
        rows = data if isinstance(data, list) else data['jobs']
        results.extend(rows)
        if len(rows) < 100:
            return results
    raise ValueError('Incomplete GitHub inventory')


def producer(run_id, mode):
    context = repo('')
    run = repo('/actions/runs/'+str(run_id))
    workflows = {'.github/workflows/build.yml':'publish', '.github/workflows/toolchains.yml':'index',
                 '.github/workflows/xolt-source.yml':'promote', '.github/workflows/xolt-compare.yml':'publish'}
    if (run['id'] != run_id or run['path'] not in workflows or run['repository']['id'] != context['id']
        or (run.get('head_repository') or {}).get('id') != context['id'] or run['head_branch'] != context['default_branch']
        or run['event'] not in {'push', 'schedule', 'workflow_dispatch'}):
        raise ValueError('Untrusted producer')
    if mode == 'kernel-tag' and not run['path'].endswith('/build.yml'):
        raise ValueError('Expected official Linux build')
    if run['status'] != 'completed' or (mode == 'route' and run['conclusion'] != 'success'):
        return {}
    jobs = pages(f"/actions/runs/{run_id}/attempts/{number(run['run_attempt'])}/jobs")
    if not any(j['name'] == workflows[run['path']] and j['conclusion'] == 'success' for j in jobs):
        return {}
    payload = dict(run_id=run_id)
    if run['path'] != '.github/workflows/build.yml':
        return dict(event='toolchain-updated', payload=payload)
    releases = pages('/releases')
    release = find_release(run, releases)
    if repo('/commits/'+release['tag_name'])['sha'] != run['head_sha']:
        raise ValueError('Published tag points to a different producer commit')
    if mode == 'kernel-tag':
        return dict(tag=release['tag_name'])
    if packages_changed(release, releases):
        payload['tag'] = release['tag_name']
        return dict(event='kernel-build-completed', payload=payload)
    return {}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['route', 'kernel-tag'])
    parser.add_argument('run_id', type=number)
    args = parser.parse_args()
    item = producer(args.run_id, args.mode)
    if args.mode == 'kernel-tag':
        print(item.get('tag', ''))
    else:
        with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
            print('event='+item.get('event',''), file=output)
            print('payload='+json.dumps(item.get('payload', {}), separators=(',', ':')), file=output)
