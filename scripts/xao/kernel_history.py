"""Inventory upstream release archives and select one missing standard build for XAO."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

from github_api import REPOSITORY
from schedule import recipe_digest, upstream
from store import Queue

ROOT = 'https://cdn.kernel.org/pub/linux/kernel/'
VERSION = r'[0-9]+\.[0-9]+(?:\.[0-9]+)*(?:[a-zA-Z]\+?|-(?:dontuse|rc[0-9]+|pre[0-9]+|test[0-9]+))?'
MAINLINE = 'https://github.com/torvalds/linux.git'
TAG_PAGE = 'https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tag/?h=v'
RC = r'[0-9]+\.[0-9]+(?:\.[0-9]+)?-rc[1-9][0-9]*'
FORMATS = ('xz', 'bz2', 'gz', 'Z', 'z')
SERIES = r'v[0-9]+\.(?:[0-9]+|x)(?:\.[0-9]+)?/'


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.names = set()

    def handle_starttag(self, tag, attrs):
        name = dict(attrs).get('href') or ''
        if tag == 'a' and re.fullmatch(r'[A-Za-z0-9.+%_-]+/?', name) and not name.startswith('.'):
            self.names.add(name)


def listing(folder):
    html = subprocess.check_output(['curl', '--fail', '--silent', '--show-error', '--retry', '3',
                                    '--max-time', '50', ROOT + folder], text=True)
    parser = Links()
    parser.feed(html)
    if not parser.names:
        raise ValueError(f'Missing directory index at {ROOT}{folder}')
    return parser.names


def directories(folder, links):
    if not folder:
        return [s for s in links if re.fullmatch(SERIES, s) or s == 'Historic/']
    allowed = {'Historic/': {'old-versions/', 'v0.99/'}, 'Historic/old-versions/': {'old/', 'tytso/'},
               'v2.6/': {'longterm/'}}
    return [folder + s for s in links if s in allowed.get(folder, ()) or
            (folder.endswith('/longterm/') and re.fullmatch(SERIES, s))]


def sources(folder, links):
    for href in sorted(links):
        name = unquote(href)
        prefix = r'(?:linux-|v)' if folder == 'v1.1/' else 'linux-'
        tar = re.fullmatch(rf'{prefix}({VERSION})\.tar\.(xz|bz2|gz|Z|z)', name)
        patch = re.fullmatch(rf'patch-({VERSION})\.(xz|bz2|gz|Z|z)', name)
        old = re.fullmatch(r'patch([0-9]+)\.(xz|bz2|gz|Z|z)', name) if folder in ('v1.0/', 'v1.1/') else None
        match = tar or patch or old
        if match:
            version = folder[1:-1] + '.' + match[1] if old else match[1]
            kind = 'tarball' if tar else 'patch'
            ext = match[2]
            signature = href.rsplit('.', 1)[0] + '.sign'
            binary = bool(re.fullmatch(r'[1-9][0-9]*\.(?:0|[1-9][0-9]*)(?:\.[1-9][0-9]*)?', version)
                          and tuple(map(int, version.split('.')[:2])) >= (3, 7)
                          and folder == 'v' + version.split('.')[0] + '.x/'
                          and tar and ext == 'xz' and signature in links)
            yield version, (not binary, not tar, FORMATS.index(ext), folder), {
                'source': ROOT + folder + href, 'source_kind': kind, 'dual_arch_candidate': binary}


def archive_name(version, url):
    if not url.startswith(ROOT):
        raise ValueError('Expected kernel.org archive URL')
    folder, sep, href = url[len(ROOT):].rpartition('/')
    if not sep or not re.fullmatch(r'[A-Za-z0-9.-]+(?:/[A-Za-z0-9.-]+)*', folder) or '..' in folder.split('/'):
        raise ValueError('Invalid archive directory')
    if not re.fullmatch(r'[A-Za-z0-9.+%-]+', href) or not any(
            v == version for v, _, _ in sources(folder + '/', [href])):
        raise ValueError('Archive name does not match the requested version')
    return unquote(href)


def inventory(read=listing):
    pending = ['']
    best = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        while pending:
            children = []
            for folder, links in zip(pending, pool.map(read, pending)):
                children.extend(directories(folder, links))
                for version, rank, row in sources(folder, links):
                    if version not in best or rank < best[version][0]:
                        best[version] = rank, row
            pending = sorted(set(children))
    if '0.01' not in best:
        raise ValueError('No Historic/linux-0.01 archive in upstream inventory')
    return {version: row for version, (_, row) in best.items()}


def mainline_candidates():
    refs = subprocess.check_output(['git', 'ls-remote', '--refs', '--tags', MAINLINE, 'refs/tags/v*-rc*'],
                                   text=True, timeout=90)
    candidates = {}
    for line in refs.splitlines():
        match = re.fullmatch(rf'([a-f0-9]{{40}})\s+refs/tags/v({RC})', line)
        if match:
            oid, version = match.groups()
            candidates[version] = dict(source=TAG_PAGE + version, source_kind='git-tag', tag_object=oid,
                                       dual_arch_candidate=False)
    if not candidates:
        raise ValueError('No mainline release candidate tags found')
    return candidates


def retain_archives(rows, prior):
    """Keep previously indexed upstream sources when an index drops or temporarily lags a release."""
    for old in prior:
        version, url = old['version'], old.get('source')
        if version in rows or not url:
            continue
        record = dict(source=url, previously_indexed=True, dual_arch_candidate=False)
        if old['source_kind'] == 'git-tag':
            oid = old.get('tag_object', '')
            if not re.fullmatch(RC, version) or url != TAG_PAGE + version or not re.fullmatch(r'[a-f0-9]{40}', oid):
                raise ValueError('Invalid previous mainline reference')
            record.update(source_kind='git-tag', tag_object=oid)
        else:
            name = archive_name(version, url)
            record['source_kind'] = 'tarball' if '.tar.' in name else 'patch'
        rows[version] = record


def public_tags():
    # Ask gh to stream page-by-page and retain only release metadata needed by the index.
    query = ('.[] | select((.draft or .prerelease) == false and .published_at != null) | '
             'select([.assets[] | select(.state == "uploaded") | .name] | '
             'contains(["InRelease","SHA256SUMS.sig","build-info-amd64.json","build-info-arm64.json"])) | .tag_name')
    data = subprocess.check_output(['gh', 'api', '--paginate', f'repos/{REPOSITORY}/releases?per_page=100',
                                    '--jq', query], text=True)
    tags = defaultdict(list)
    for tag in data.splitlines():
        match = re.fullmatch(r'kernel-v([0-9.]+)-r([1-9][0-9]*)', tag)
        if match:
            tags[match[1]].append(tag)
    return {v: sorted(group, key=lambda t: int(t.rsplit('r', 1)[1]), reverse=True) for v, group in tags.items()}


def order(version):
    return tuple(int(n) for n in re.findall(r'[0-9]+', version)), version


def backfill_due(attempts, recipe, now):
    if not attempts:
        return True
    if not recipe:
        return False
    same = [r for r in attempts if r.get('recipe') == recipe]
    if not same:
        return True
    last = same[0]
    when = last.get('completed_at') or last.get('attempted_at')
    return (len(same) < 3 and last['status'] == 'completed'
            and last.get('conclusion') in ('failure', 'timed_out', 'cancelled') and bool(when)
            and now - datetime.fromisoformat(when) >= timedelta(hours=6))


def make_catalog(rows, stable, published, requests, *, recipe='', now=None):
    now = now or datetime.now(timezone.utc)
    recent = defaultdict(list)
    for row in requests.values():
        if row['event'] == 'historical-kernel' and row['inputs'].get('publish'):
            recent[row['identity']].append(row)
    busy = any(row['status'] != 'completed' for group in recent.values() for row in group)
    selected = ''
    catalog = []
    for v in sorted(rows.keys() | published.keys(), key=order, reverse=True):
        item = dict(version=v, **rows.get(v, {'dual_arch_candidate': False}), releases=published.get(v, []))
        attempts = sorted(recent[v], key=lambda r: r['created_at'], reverse=True)
        if attempts:
            last = attempts[0]
            item['last_attempt'] = last.get('url') or f'https://github.com/{REPOSITORY}/actions/runs/{last["request_run"]}'
            item['result'] = last.get('conclusion') or last['status']
        if (not selected and not busy and not item['releases'] and
                item['dual_arch_candidate'] and order(v) < order(stable) and backfill_due(attempts, recipe, now)):
            selected = v
        catalog.append(item)
    return catalog, selected


def write_catalog(directory, catalog):
    directory.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    base = 'https://github.com/' + REPOSITORY
    for row in catalog:
        version = row['version']
        series = re.match(r'[0-9]+\.[0-9]+', version)[0]
        source = f'[{row["source_kind"]}]({row["source"]})' if 'source' in row else '—'
        if row.get('previously_indexed'):
            source += '（此前上游记录）'
        if row.get('source_tag'):
            source += f' · [归档发行]({base}/releases/tag/{row["source_tag"]})'
        packages = ' · '.join(f'[{tag.rsplit("-", 1)[1]}]({base}/releases/tag/{tag})' for tag in row['releases'])
        status = f'[{row["result"]}]({row["last_attempt"]})' if 'last_attempt' in row else '—'
        if not packages:
            packages = ('待补建或重试' if row['dual_arch_candidate'] else '仅上游源码')
        groups[series].append(f'| {version} | {source} | {packages} | {status} |')
    index = ['# Linux 历史内核', '', f'共 {len(catalog)} 个版本，按系列浏览。固定版本的 APT 地址见各 Release。',
             '', '[完整 JSON](catalog.json)', '', '| 系列 | 版本数 |', '| --- | ---: |']
    for series, lines in groups.items():
        index.append(f'| [Linux {series}]({series}.md) | {len(lines)} |')
        header = [f'# Linux {series}', '', '| 版本 | 上游源码 | 双架构发行 | 最近补建 |', '| --- | --- | --- | --- |']
        (directory / f'{series}.md').write_text('\n'.join(header + lines) + '\n')
    (directory / 'README.md').write_text('\n'.join(index) + '\n')
    (directory / 'catalog.json').write_text(json.dumps(catalog, indent=1, ensure_ascii=False) + '\n')


def next_source(catalog, published, requested, previous):
    by_version = {row['version']: row for row in catalog if 'source' in row}
    for v, row in by_version.items():
        row.pop('source_tag', None)
        if 'source-v' + v in published:
            row['source_tag'] = 'source-v' + v
    if requested:
        if requested not in by_version:
            raise ValueError('Requested version is absent from the upstream archive')
        return by_version[requested]
    # Rotate after unsuccessful attempts so an unavailable file cannot block the archive.
    pending = sorted((v for v, r in by_version.items() if not r['dual_arch_candidate'] and not r.get('previously_indexed') and 'source_tag' not in r),
                     key=order)
    if not pending:
        return {}
    choice = next((v for v in pending if previous and order(v) > order(previous)), pending[0])
    return by_version[choice]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--source-version', default='')
    mode.add_argument('--catalog-only', action='store_true')
    args = parser.parse_args()
    rows = {**mainline_candidates(), **inventory()}
    stable = upstream('stable')
    if stable not in rows:
        # CDN directory listings may lag the feed and signed tarball by several hours.
        exact = subprocess.check_output(['python3', 'get-newest-version.py', 'exact', '--version', stable,
                                         '--format', 'json'], text=True)
        source = json.loads(exact)
        if source['version'] != stable:
            raise ValueError('Unexpected version in signed-source lookup')
        rows[stable] = dict(source=source['source'], source_kind='tarball', dual_arch_candidate=True)
    previous = args.directory / 'catalog.json'
    if previous.exists():
        retain_archives(rows, json.loads(previous.read_text()))
    recipe = '' if args.catalog_only else recipe_digest('build.yml')
    catalog, version = make_catalog(rows, stable, public_tags(), Queue().rows, recipe=recipe)
    tags = subprocess.check_output(['gh', 'api', '--paginate', f'repos/{REPOSITORY}/releases?per_page=100',
                                    '--jq', '.[] | select(.draft == false and .prerelease == false) | .tag_name'],
                                   text=True).splitlines()
    cursor = args.directory / 'source-cursor.txt'
    selected = next_source(catalog, set(tags), args.source_version, cursor.read_text().strip() if cursor.exists() else '')
    write_catalog(args.directory, catalog)
    if args.catalog_only:
        version, selected = '', {}
    if selected and not args.source_version:
        cursor.write_text(selected['version'] + '\n')
    print(f'{len(catalog)} upstream/project versions. Next historical build: {version or "none"}.')
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        print('version=' + version, file=output)
        print('source_version=' + selected.get('version', ''), file=output)
        print('source_url=' + selected.get('source', ''), file=output)
        print('source_oid=' + selected.get('tag_object', ''), file=output)


if __name__ == '__main__':
    main()
