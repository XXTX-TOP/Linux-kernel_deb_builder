#!/usr/bin/env python3
"""Export versioned, source-qualified static API files for the download center."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener, urlopen

from apt_mirrors import mirror_list
from validated_artifacts import NoArtifact, RunIndex, in_job
from lab_records import WORKFLOWS as LAB_WORKFLOWS, historical_rows, report_rows
from xao.github_api import download_artifact, get_page

from center_records import (
    BUILD_ARTIFACT, arch_statistics, archived_deb_sizes, benchmark_row, compatibility_rows, compilation_record,
    config_values, download_history, job_record, kernel_debs, release_rows, security_rows, selected_members, validate_bundle,
)

ROOT = Path(__file__).resolve().parents[1]
ARCHES = ("amd64", "arm64")
UPSTREAM = "https://www.kernel.org/releases.json"
CISA = "https://github.com/cisagov/kev-data"
WORKFLOWS = {"build.yml", "recover.yml", "benchmark.yml"} | LAB_WORKFLOWS
CONFIGS = [
    ("amd64", "generic", "config", "complete"),
    ("arm64", "generic", "config-x/arm64/desktop.config", "fragment"),
    ("all", "balanced", "configs/balanced/common.config", "fragment"),
    ("all", "minimal", "configs/minimal/common.config", "fragment"),
    *((a, "minimal", f"configs/minimal/{a}.config", "fragment") for a in ARCHES),
]


def gh_api(endpoint, raw=False, pages=False):
    result = []
    page = 1
    while True:
        url = endpoint if page == 1 else f"{endpoint}{'&' if '?' in endpoint else '?'}page={page}"
        data, more = get_page(url, raw=raw, wait_budget=3600)
        if not pages:
            return data
        result.append(data)
        if not more:
            return result
        page += 1


def cached_jobs(run, cached):
    # Kernel provenance and recovery always use fresh job records. Other completed jobs are UI history.
    if not cached or run['path'].endswith(('/build.yml', '/recover.yml')) or run['status'] != 'completed':
        return None
    current = (run['id'], run['head_sha'], run['run_attempt'], run['updated_at'], run['html_url'], run['conclusion'])
    saved = tuple(cached.get(k) for k in ('id','sha','attempt','updated_at','url','conclusion'))
    jobs = cached.get('jobs')
    if current != saved or not isinstance(jobs, list) or not jobs:
        return None
    for job in jobs:
        if (not isinstance(job, dict) or type(job.get('id')) is not int or job.get('status') != 'completed'
                or job.get('url') != f"{run['html_url']}/job/{job['id']}" or job.get('log_url') != job['url']):
            return None
    return jobs


def read_runs(api, meta):
    branch = meta["default_branch"]
    limits = {"build.yml": 18, "recover.yml": 4, "benchmark.yml": 6}
    workflows = gh_api(f"{api}/actions/workflows?per_page=100")["workflows"]
    selected = []
    for workflow in workflows:
        filename = workflow["path"].removeprefix(".github/workflows/")
        if filename not in WORKFLOWS:
            continue
        query = f"branch={quote(branch, safe='')}&per_page={limits.get(filename, 4)}"
        runs = gh_api(f"{api}/actions/workflows/{workflow['id']}/runs?{query}")["workflow_runs"]
        selected.extend(r for r in runs if r["path"] == workflow["path"] and r["head_branch"] == branch
                        and r["head_repository"] and r["head_repository"]["id"] == meta["id"]
                        and r["event"] in ("push", "workflow_dispatch", "schedule"))
    selected.sort(key=lambda r: r["run_started_at"], reverse=True)

    artifacts_by_run = defaultdict(list)
    for page in gh_api(f'{api}/actions/artifacts?per_page=100', pages=True):
        for item in page['artifacts']:
            origin = item.get('workflow_run') or {}
            if origin.get('head_repository_id') == meta['id'] and origin.get('repository_id') == meta['id']:
                artifacts_by_run[origin['id']].append(item)
    try:
        previous = previous_statistics(meta['full_name'], name='builds', limit=4*1024*1024) or {}
    except (OSError, ValueError):
        previous = {}
    history = {r['id']:r for r in previous.get('items', []) if isinstance(r, dict) and type(r.get('id')) is int
               and previous.get('source') == 'https://github.com/'+meta['full_name']+'/actions'}

    def enrich(r):
        run_id = r['id']
        jobs = cached_jobs(r, history.get(run_id))
        if jobs is None:
            jobs = [job_record(j) for p in gh_api(f"{api}/actions/runs/{run_id}/jobs?filter=all&per_page=100", pages=True)
                    for j in p['jobs']]
        artifacts = [a for a in artifacts_by_run[run_id] if a['workflow_run']['head_sha'] == r['head_sha']]
        url = r["html_url"]
        return dict(id=run_id, attempt=r["run_attempt"], number=r["run_number"], title=r["display_title"], workflow=r["name"],
                    path=r["path"], event=r["event"], status=r["status"], conclusion=r["conclusion"],
                    started_at=r["run_started_at"], updated_at=r["updated_at"], sha=r["head_sha"], url=url,
                    jobs=jobs,
                    artifacts=[dict(id=a["id"], name=a["name"], size=a["size_in_bytes"], digest=a.get("digest"),
                                    expired=a["expired"], created_at=a["created_at"], workflow_run=a["workflow_run"], url=f"{url}/artifacts/{a['id']}") for a in artifacts])
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(enrich, selected))


def recovery_checks(api, run, result):
    if run["path"] != ".github/workflows/recover.yml" or run["conclusion"] != "success":
        return
    matches = [re.fullmatch(r"recovered-(\d+\.\d+(?:\.\d+)?(?:-rc\d+)?)-(amd64|arm64)-(generic|balanced|minimal)", a["name"])
               for a in run["artifacts"] if not a["expired"]]
    scopes = [match.groups() for match in matches if match]
    if len(scopes) != 1:
        return
    version, arch, profile = scopes[0]
    for job in run["jobs"]:
        if job["conclusion"] != "success" or job["name"] != "recover":
            continue
        # Keep only final platform and success markers. The raw log is never served by Pages.
        log = subprocess.check_output(["gh", "api", "--allow-escape-sequences", f"{api}/actions/jobs/{job['id']}/logs"],
                                      timeout=90).decode(errors="replace")
        result["compatibility"].extend(compatibility_rows(log, version, arch, profile, "recovery_job", job["url"]))


def artifact_files(api, a, directory, names):
    digest = a["digest"]
    if not digest or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Artifact lacks GitHub SHA-256 digest")
    local = directory / digest[7:]
    if not local.exists():
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as blob:
            partial = Path(blob.name)
            try:
                download_artifact(f"{api}/actions/artifacts/{a['id']}/zip", blob, wait_budget=3600, timeout=900)
            except BaseException:
                partial.unlink(missing_ok=True)
                raise
        partial.rename(local)
    if local.stat().st_size != a["size"] or hashlib.sha256(local.read_bytes()).hexdigest() != digest[7:]:
        local.unlink()
        raise ValueError(f"GitHub digest mismatch: {a['name']}")
    return selected_members(local, names)


def native_artifacts(api, run):
    index = RunIndex(api.removeprefix("repos/"), run["id"], run["sha"], run["attempt"],
                     run["artifacts"], run["jobs"])
    selected = {}
    run["native_artifact_index"] = True
    for asset in run["artifacts"]:
        match = BUILD_ARTIFACT.fullmatch(asset["name"])
        if not match or not asset["name"].startswith("linux-") or asset["expired"]:
            continue
        version, arch, profile = match.groups()
        key = (version, arch, profile or "generic")
        if key not in selected:
            try:
                selected[key] = index.select(arch, key[2], version)
            except NoArtifact:
                selected[key] = None
            except (ValueError, KeyError) as exc:
                print(f"Skipping unverifiable native artifact in run {run['id']}: {exc}", file=sys.stderr)
                selected[key] = None
        package = selected[key]
        if package and asset["id"] == package["id"]:
            asset.update(validated_job=package["validation_job_id"], validated_attempt=package["attempt"])
    return index, selected


def is_native_record(a, package, version, arch, profile, index):
    name = a["name"]
    if name.startswith("metadata-"):
        suffix = f"-attempt-{package['attempt']}" if package["name"].endswith(f"-attempt-{package['attempt']}") else ""
        if name != f"metadata-{version}-{arch}-{profile}{suffix}" or not any(
            j["name"].split(" / ")[-1] == f"Validate {version} · {arch}" and j["conclusion"] == "success"
            and j["id"] == package["validation_job_id"] and in_job(a, j) for j in index.jobs
        ):
            return False
    elif a["id"] != package["id"]:
        return False
    return True


def collect_native_record(api, run, a, directory, result, seen, key):
    version, arch, profile = key
    url = a["url"]
    files = artifact_files(api, a, directory, {"build-info.json", "kernel.config", "compatibility.log", "ccache.txt", "SHA256SUMS"})
    if not {"build-info.json", "kernel.config", "SHA256SUMS"} <= files.keys():
        return
    validate_bundle(files)
    info = json.loads(files["build-info.json"])
    if (info.get("arch") != arch or info.get("version") != version or
            info.get("tested_commit") != run["sha"] or info.get("compatibility_passed") is not True or
            info.get("profile", "generic") != profile):
        return
    seen.add((version, arch, profile))
    sizes = archived_deb_sizes(directory / a["digest"][7:], info, files["SHA256SUMS"].decode().splitlines())
    result["compile_records"].append(compilation_record(info, files.get("ccache.txt", b"").decode(),
                                                        sizes, "validated_artifact", url))
    result["configs"].append(dict(id=f"artifact-{a['id']}", name=info["kernelrelease"], arch=arch, profile=profile,
                                  version=version, source_kind="validated_artifact", scope="complete", url=url,
                                  values=config_values(files["kernel.config"].decode())))
    result["compatibility"].extend(compatibility_rows(files.get("compatibility.log", b"").decode(),
                                                    version, arch, profile, "validated_artifact", url))


def collect_run_artifact(api, run, a, directory, result, index, selected, seen):
    name, url = a["name"], a["url"]
    if name.startswith("lab-report-") and Path(run["path"]).name in LAB_WORKFLOWS | {"build.yml"}:
        files = artifact_files(api, a, directory, {"report.json"})
        result["lab"].extend(report_rows(files, run, a))
        return a["size"]
    if run["path"].endswith("/benchmark.yml") and run["conclusion"] == "success" and re.fullmatch(r"qemu-benchmark-(amd64|arm64)", name):
        files = artifact_files(api, a, directory, {"samples.csv", "baseline.json", "candidate.json"})
        row = benchmark_row(files, name.split("-")[-1], run["id"], url)
        if row:
            result["benchmarks"].append(row)
        return a["size"]
    match = BUILD_ARTIFACT.fullmatch(name)
    if match and run["path"].endswith("/build.yml"):
        version, arch, profile = match.groups()
        key = (version, arch, profile or "generic")
        package = selected.get(key)
        if key not in seen and package and is_native_record(a, package, *key, index):
            collect_native_record(api, run, a, directory, result, seen, key)
            return a["size"]
    return 0


def collect_artifacts(api, runs, directory, result):
    seen = set()
    downloaded = 0
    for run in runs:
        recovery_checks(api, run, result)
        index, selected = native_artifacts(api, run)
        for a in sorted(run["artifacts"], key=lambda record: not record["name"].startswith("metadata-")):
            if a["expired"] or not a["digest"] or a["size"] > 40_000_000 or downloaded + a["size"] > 140_000_000:
                continue
            downloaded += collect_run_artifact(api, run, a, directory, result, index, selected, seen)


def release_evidence(repository, releases, directory, result):
    key = directory / "release.gpg"
    subprocess.run(["gpg", "--batch", "--yes", "--dearmor", "--output", key, ROOT / "keys/release.asc"], check=True)
    for release in releases[:10]:
        names = {a["name"]: a for a in release["assets"]}
        tag = release["tag"]
        wanted = {"SHA256SUMS", "SHA256SUMS.sig"}
        if not wanted <= names.keys():
            continue
        for arch in ARCHES:
            wanted.update({f"kernel-{arch}.config", f"compatibility-{arch}.log", f"build-info-{arch}.json"} & names.keys())
        if any(names[n]["size"] > 4 * 1024 * 1024 for n in wanted):
            continue
        dest = directory / tag
        dest.mkdir()
        def download(name):
            url = f"https://github.com/{repository}/releases/download/{tag}/{name}"
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "--fail", "--location",
                            "--silent", "--show-error", "--retry", "3", "--max-time", "45",
                            "--max-filesize", "4194304", "--output", dest/name, url], check=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(download, sorted(wanted)))
        subprocess.run(["gpgv", "--keyring", key, dest / "SHA256SUMS.sig", dest / "SHA256SUMS"], check=True)
        files = {n: (dest / n).read_bytes() for n in wanted - {"SHA256SUMS.sig"}}
        validate_bundle(files)
        release["signature_verified"] = True
        append_signed_records(release, names, files, result)


def append_signed_records(release, names, files, result):
    tag = release["tag"]
    for arch in ARCHES:
        cfg, log, record = f"kernel-{arch}.config", f"compatibility-{arch}.log", f"build-info-{arch}.json"
        if record not in files:
            continue
        info = json.loads(files[record])
        if info["arch"] != arch or info["version"] != release["version"]:
            raise ValueError("Signed build record does not match release identity")
        profile = info.get("profile", "generic")
        sizes = {}
        manifest = files["SHA256SUMS"].decode().splitlines()
        for kind, filename in kernel_debs(info).items():
            asset = names.get(filename)
            if asset and asset.get("digest"):
                digest = asset["digest"].removeprefix("sha256:")
                if manifest.count(f"{digest}  {filename}") != 1:
                    raise ValueError("Public Debian asset does not match signed release manifest")
                sizes[kind] = asset["size"]
        result["compile_records"].append(compilation_record(info, "", sizes, "signed_release", names[record]["url"]))
        if cfg in files:
            result["configs"].append(dict(id=f"{tag}-{arch}", name=info["kernelrelease"], arch=arch,
                                          profile=profile, version=info["version"], source_kind="signed_release",
                                          scope="complete", url=names[cfg]["url"], values=config_values(files[cfg].decode())))
        if log in files and info.get("compatibility_passed") is True:
            result["compatibility"].extend(compatibility_rows(files[log].decode(), info["version"], arch,
                                                            profile, "signed_release", names[log]["url"]))


def previous_statistics(repository, name='statistics', limit=256*1024):
    owner, project = repository.split("/")
    host = owner.lower() + ".github.io"
    prefix = "" if project.lower() == host else "/" + quote(project, safe="")
    path = prefix + "/api/v1/"+name+".json"
    url = f"https://{host}{path}"

    class PagesRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            target = urlsplit(newurl)
            if target.scheme != "https" or target.netloc != host or target.path != path or target.query:
                raise ValueError("Previous statistics must be read from the same GitHub Pages project")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    try:
        with build_opener(PagesRedirect()).open(url, timeout=20) as response:
            data = response.read(limit + 1)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if len(data) > limit:
        raise ValueError("Previous statistics response too large")
    return json.loads(data)


def analytics_snapshot(api, context, cache):
    workflow = gh_api(api + '/actions/workflows/actions-analytics.yml')
    listing = gh_api(f"{api}/actions/workflows/{workflow['id']}/runs?status=success&branch={context['default_branch']}&per_page=3")
    for r in listing['workflow_runs']:
        if (r['head_repository']['id'] != context['id'] or r['repository']['id'] != context['id']
            or r['path'] != '.github/workflows/actions-analytics.yml' or r['event'] not in ('schedule','workflow_dispatch')):
            continue
        items = gh_api(f"{api}/actions/runs/{r['id']}/artifacts?per_page=100")['artifacts']
        name = f"xao-analytics-{r['id']}-{r['run_attempt']}"
        for a in items:
            if a['name'] != name or a['expired'] or a['workflow_run']['head_sha'] != r['head_sha'] or a['size_in_bytes'] > 1048576:
                continue
            blob = artifact_files(api, dict(a,size=a['size_in_bytes']), cache, {'actions-analytics.json'})
            report = json.loads(blob['actions-analytics.json'])
            if report['schema_version'] != 1 or report['repository'] != context['full_name'] or report['source'] != r['html_url']:
                raise ValueError('Actions Analytics evidence identity mismatch')
            return [report]
    return []


def build_statistics(result, repository, repo, stamp):
    runs = [r for r in result["builds"] if r["path"].endswith("/build.yml")]
    result["statistics"] = [dict(runs=len(runs), success=sum(r["conclusion"] == "success" for r in runs),
                                 failed=sum(r["conclusion"] in ("failure", "timed_out") for r in runs),
                                 cancelled=sum(r["conclusion"] == "cancelled" for r in runs),
                                 skipped=sum(r["conclusion"] == "skipped" for r in runs),
                                 in_progress=sum(r["status"] != "completed" for r in runs), releases=len(result["releases"]),
                                 downloads=sum(a["downloads"] for r in result["releases"] for a in r["assets"]))]
    stats = result["statistics"][0]
    stats["architectures"] = arch_statistics(runs)
    stats["compile_records"] = []
    observed = set()
    for record in result.pop("compile_records"):
        key = (record["arch"], record["deb_version"], record["kernelrelease"], record["commit"])
        if key not in observed:
            observed.add(key)
            stats["compile_records"].append(record)
    stats["download_history"] = download_history(previous_statistics(repository), repo,
                                                 datetime.fromisoformat(stamp).date(), stats["downloads"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--artifact-cache", type=Path, help="reuse previously downloaded ZIPs after rechecking their GitHub digest")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("Invalid GitHub repository")
    collection_started = datetime.now(timezone.utc).isoformat()
    api = f"repos/{args.repository}"
    repo = f"https://github.com/{args.repository}"
    meta = gh_api(api)
    if meta["private"] or meta["full_name"].lower() != args.repository.lower():
        raise ValueError("Download center requires a public source repository")
    with urlopen(UPSTREAM, timeout=30) as response:
        feed = json.load(response)
    stamp = datetime.now(timezone.utc).isoformat()
    result = dict(versions=[], releases=[], builds=[], statistics=[], compatibility=[], benchmarks=[], security=[], configs=[],
                  compile_records=[], lab=[])
    for row in feed["releases"]:
        result["versions"].append(dict(version=row["version"], channel=row["moniker"], eol=row.get("iseol", False),
                                       date=row["released"]["isodate"], source_url=row.get("source"), url=row.get("gitweb") or UPSTREAM,
                                       latest_stable=row["version"] == feed["latest_stable"]["version"]))
    pages = gh_api(f"{api}/releases?per_page=100", pages=True)
    result["releases"] = release_rows(repo, [row for page in pages for row in page])
    if result["releases"]:
        latest = gh_api(f"{api}/releases/latest")["tag_name"]
        for row in result["releases"]:
            row["latest"] = row["tag"] == latest
    # The revision identifies the exact tracked configuration that this export describes.
    commit = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    for arch, profile, file, scope in CONFIGS:
        result["configs"].append(dict(id=file, name=file, arch=arch, profile=profile, version=None,
                                      source_kind="repository", scope=scope, url=f"{repo}/blob/{commit}/{file}",
                                      values=config_values((ROOT / file).read_text())))
    result["builds"] = read_runs(api, meta)
    with tempfile.TemporaryDirectory() as temp:
        cache = args.artifact_cache or Path(temp)
        cache.mkdir(parents=True, exist_ok=True)
        collect_artifacts(api, result["builds"], cache, result)
        result["actions-analytics"] = analytics_snapshot(api, meta, cache)
        release_evidence(args.repository, result["releases"], Path(temp), result)
    result["lab"].extend(historical_rows(result["compatibility"], result["benchmarks"]))
    kev = gh_api("repos/cisagov/kev-data/contents/known_exploited_vulnerabilities.json", raw=True)
    result["security"] = security_rows(kev)
    build_statistics(result, args.repository, repo, stamp)
    sources = dict(lab=repo + "/actions", versions=UPSTREAM, releases=repo + "/releases", builds=repo + "/actions", statistics=repo,
                   security=CISA, configs=repo, compatibility=repo + "/actions", benchmarks=repo + "/actions/workflows/benchmark.yml")
    sources["actions-analytics"] = repo + "/actions/workflows/actions-analytics.yml"
    args.output.mkdir(parents=True, exist_ok=True)
    for key, items in result.items():
        out = {"generated_at": stamp, "source": sources[key], "items": items}
        (args.output / f"{key}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    if args.output.parts[-2:] == ("api", "v1"):
        site = args.output.resolve().parent.parent
        if os.environ.get('GITHUB_RUN_ID') and os.environ.get('GITHUB_REPOSITORY') == args.repository:
            record = dict(repository=args.repository, commit=commit, run_id=int(os.environ['GITHUB_RUN_ID']),
                          collection_started_at=collection_started)
            (args.output/'deployment.json').write_text(json.dumps(record)+'\n')
        (site / "apt").mkdir(exist_ok=True)
        (site / "apt/mirrors.txt").write_text(mirror_list(args.repository, result["releases"]))
        subprocess.run([sys.executable, ROOT / "scripts/formats/public-index.py", args.repository, site], cwd=ROOT, check=True)
        subprocess.run([sys.executable, ROOT / "openwrt/public-feeds.py", args.repository, site], cwd=ROOT, check=True)
        subprocess.run([sys.executable, ROOT / "openwrt/public-index.py", args.repository,
                        site / "api/v1/openwrt-releases.json"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
