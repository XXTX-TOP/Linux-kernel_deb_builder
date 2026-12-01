"""Normalize public records for the download center. All links point to their evidence."""
import csv
from datetime import date, datetime, timedelta
import hashlib
import io
import json
import re
import statistics
import zipfile
from urllib.parse import quote

TAG = re.compile(r"kernel-v(\d+\.\d+(?:\.\d+)?)-r([1-9]\d*)")
BUILD_ARTIFACT = re.compile(r"(?:metadata|linux)-(\d+\.\d+(?:\.\d+)?(?:-rc\d+)?)-(amd64|arm64)(?:-(generic|balanced|minimal))?(?:-attempt-[1-9][0-9]*)?")
METRICS = {"boot_ns": "Boot to PID 1", "getpid_ns": "200,000 getpid", "pipe_ns": "5,000 pipe round trips"}


def release_rows(repo_url, records):
    result = []
    for row in records:
        tag = row["tag_name"]
        match = TAG.fullmatch(tag)
        if not match or row["draft"] or row["prerelease"] or not row.get("published_at"):
            continue
        assets = []
        for item in row["assets"]:
            name = item["name"]
            url = f"{repo_url}/releases/download/{tag}/{quote(name, safe='')}"
            if (not re.fullmatch(r"[\w.+~-]+", name) or item["state"] != "uploaded" or
                    item["size"] <= 0 or item["browser_download_url"] != url):
                continue
            arch = re.search(r"[_-](amd64|arm64|all)(?:\.\w+)?$", name)
            assets.append(dict(name=name, url=url, size=item["size"], downloads=item["download_count"],
                               arch=arch[1] if arch else None, digest=item.get("digest")))
        result.append(dict(tag=tag, version=match[1], revision=int(match[2]), published_at=row["published_at"],
                           url=f"{repo_url}/releases/tag/{tag}", assets=assets))
    return sorted(result, key=lambda r: r["published_at"], reverse=True)


def config_values(text):
    result = {}
    for line in text.splitlines():
        enabled = re.fullmatch(r"(CONFIG_[A-Za-z0-9_]+)=(.*)", line)
        disabled = re.fullmatch(r"# (CONFIG_[A-Za-z0-9_]+) is not set", line)
        if enabled:
            result[enabled[1]] = enabled[2]
        elif disabled:
            result[disabled[1]] = "n"
    return result


def compatibility_rows(log, version, arch, profile, source_kind, url):
    results = []
    distro = None
    platform = re.compile(r"Testing (debian:[\w.-]+|ubuntu:[\w.-]+) \(sha256:[a-f0-9]{64}\) on " + re.escape(arch))
    release = re.escape(version) + r"(?:-[A-Za-z0-9.+~-]+)?"
    package_version = re.escape(version.replace("-rc", "~rc")) + r"-[1-9][0-9]*"
    passed = re.compile(r"Install, initramfs, external module and purge passed: linux-image-" +
                        release + " " + package_version + r" \(" + re.escape(arch) + r"\)")
    for raw in log.splitlines():
        line = re.sub(r"^\d{4}-\d{2}-\d{2}T[\d:.]+Z ", "", raw)
        if line.startswith("Testing "):
            start = platform.fullmatch(line)
            distro = start[1] if start else None
        elif distro and passed.fullmatch(line):
            results.append(dict(version=version, arch=arch, profile=profile, distribution=distro,
                                status="passed", source_kind=source_kind, url=url))
            distro = None
    return results


def selected_members(zip_path, names):
    """Read only small named top-level files. Never extract or execute archive contents."""
    files = {}
    with zipfile.ZipFile(zip_path) as archive:
        for item in archive.infolist():
            if item.filename not in names:
                continue
            if item.filename in files or item.file_size > 4 * 1024 * 1024:
                raise ValueError(f"Duplicate or oversized record: {item.filename}")
            files[item.filename] = archive.read(item)
    return files


def validate_bundle(files):
    manifest = files.get("SHA256SUMS", b"").decode().splitlines()
    for name, data in files.items():
        if name == "SHA256SUMS":
            continue
        expected = f"{hashlib.sha256(data).hexdigest()}  {name}"
        if manifest.count(expected) != 1:
            raise ValueError(f"Unverified build metadata: {name}")


def kernel_debs(info):
    return {kind: f"linux-{kind}-{info['kernelrelease']}_{info['deb_version']}_{info['arch']}.deb"
            for kind in ("image", "headers")}


def archived_deb_sizes(zip_path, info, manifest):
    sizes = {}
    names = kernel_debs(info)
    with zipfile.ZipFile(zip_path) as archive:
        entries = archive.namelist()
        for kind, name in names.items():
            if name not in entries:
                continue
            if entries.count(name) != 1 or archive.getinfo(name).file_size > 512 * 1024 * 1024:
                raise ValueError("Duplicate or oversized Debian package")
            with archive.open(name) as package:
                hasher = hashlib.sha256()
                for chunk in iter(lambda: package.read(1024 * 1024), b""):
                    hasher.update(chunk)
            digest = hasher.hexdigest()
            if manifest.count(f"{digest}  {name}") != 1:
                raise ValueError(f"Package does not match the build manifest: {name}")
            sizes[kind] = archive.getinfo(name).file_size
    return sizes


def compilation_record(info, ccache_log, sizes, source_kind, url):
    def integer(value, minimum):
        return value if type(value) is int and value >= minimum else None

    hit_percent = None
    for line in ccache_log.splitlines():
        if line.startswith(("Local storage:", "Remote storage:")):
            break
        hits = re.fullmatch(r"\s*Hits:\s*(\d+)\s*/\s*(\d+)\s*\([^)]*\)\s*", line)
        if hits:
            count, total = map(int, hits.groups())
            if total and count <= total:
                hit_percent = round(100 * count / total, 2)
            break
    cache = info.get("ccache")
    if hit_percent is None and isinstance(cache, dict):
        direct = integer(cache.get("direct_hits"), 0)
        preprocessed = integer(cache.get("preprocessed_hits"), 0)
        total = integer(cache.get("cacheable_calls"), 1)
        if direct is not None and preprocessed is not None and total and direct + preprocessed <= total:
            hit_percent = round(100 * (direct + preprocessed) / total, 2)
    image, headers = [integer(sizes.get(kind, info.get(kind + "_bytes")), 1) for kind in ("image", "headers")]
    return dict(version=info["version"], kernelrelease=info["kernelrelease"], deb_version=info["deb_version"],
                arch=info["arch"], profile=info.get("profile", "generic"), commit=info.get("commit"), source_kind=source_kind,
                url=url, compile_seconds=integer(info.get("compile_seconds"), 0), parallel_jobs=integer(info.get("parallel_jobs"), 1),
                image_bytes=image, headers_bytes=headers, package_bytes=image + headers if image and headers else None,
                ccache_hit_percent=hit_percent)


def benchmark_row(files, arch, run_id, url):
    if not {"baseline.json", "candidate.json", "samples.csv"} <= files.keys():
        return None
    sides = [json.loads(files[f"{side}.json"]) for side in ("baseline", "candidate")]
    if any(side.get("arch") != arch for side in sides):
        raise ValueError("Benchmark architecture mismatch")
    sides_by_name = dict(zip(("baseline", "candidate"), sides))
    samples = {"baseline": {}, "candidate": {}}
    for row in csv.DictReader(io.StringIO(files["samples.csv"].decode())):
        variant, n = row["variant"], int(row["sample"])
        if variant not in samples or n in samples[variant] or row["release"] != sides_by_name[variant]["kernelrelease"]:
            raise ValueError("Unexpected benchmark sample")
        values = {key: int(row[key]) / 1e6 for key in METRICS}
        if min(values.values()) <= 0:
            raise ValueError("Nonpositive benchmark duration")
        samples[variant][n] = values
    if any(set(v) != set(range(6)) for v in samples.values()):
        raise ValueError("Incomplete paired benchmark")
    metrics = []
    for key, name in METRICS.items():
        medians = [statistics.median(series[i][key] for i in range(1, 6)) for series in samples.values()]
        baseline, candidate = medians
        slower = sum(samples["candidate"][i][key] > samples["baseline"][i][key] for i in range(1, 6))
        change = (candidate / baseline - 1) * 100
        metrics.append(dict(name=name, baseline_ms=baseline, candidate_ms=candidate, change_pct=change,
                            slower_pairs=slower, regression=change >= 5 and slower >= 4))
    return dict(arch=arch, run_id=run_id, url=url, metrics=metrics, baseline=sides[0]["deb_version"],
                candidate=sides[1]["deb_version"], samples_per_kernel=5)


def security_rows(feed):
    result = []
    for item in feed["vulnerabilities"]:
        if (item["vendorProject"].lower() != "linux" or "kernel" not in item["product"].lower()
                or not re.fullmatch(r"CVE-\d{4}-\d+", item["cveID"])):
            continue
        cve = item["cveID"]
        result.append(dict(id=cve, title=item["vulnerabilityName"], status="CISA KEV", date=item["dateAdded"],
                           url=f"https://www.cve.org/CVERecord?id={cve}",
                           description="CISA 已列入已知在野利用目录。本条未判定本项目发行包的受影响范围。"))
    return sorted(result, key=lambda row: row["date"], reverse=True)[:30]


def job_record(job):
    fields = ("id", "name", "status", "conclusion", "started_at", "completed_at", "runner_name", "labels", "run_attempt", "head_sha")
    result = {key: job.get(key) for key in fields}
    result["labels"] = job.get("labels") or []
    result.update(url=job["html_url"], log_url=job["html_url"], duration_seconds=None,
                  failed_step=next((step["name"] for step in job.get("steps", [])
                                    if step.get("conclusion") in ("failure", "timed_out")), None))
    if result["status"] == "completed" and result["started_at"] and result["completed_at"]:
        times = [datetime.fromisoformat(result[field].replace("Z", "+00:00")) for field in ("started_at", "completed_at")]
        if times[1] >= times[0]:
            result["duration_seconds"] = int((times[1] - times[0]).total_seconds())
    return result


def arch_statistics(runs):
    values = {arch: [] for arch in ("amd64", "arm64")}
    for run in runs:
        for job in run["jobs"]:
            stage = job["name"].split(" / ")[-1]
            target = re.fullmatch(r"Compile \S+ · (amd64|arm64)|Build Linux \S+ \((amd64|arm64)\)", stage)
            if target:
                values[target[1] or target[2]].append(job)
    result = []
    for arch, jobs in values.items():
        durations = [j["duration_seconds"] for j in jobs
                     if j["duration_seconds"] is not None and j["conclusion"] != "skipped"]
        result.append(dict(arch=arch, jobs=len(jobs), success=sum(j["conclusion"] == "success" for j in jobs),
                           failed=sum(j["conclusion"] in ("failure", "timed_out") for j in jobs),
                           cancelled=sum(j["conclusion"] == "cancelled" for j in jobs),
                           skipped=sum(j["conclusion"] == "skipped" for j in jobs),
                           in_progress=sum(j["status"] != "completed" for j in jobs),
                           total_seconds=sum(durations), median_seconds=statistics.median(durations) if durations else None))
    return result


def download_history(previous, source, today, downloads):
    points = {}
    if (isinstance(previous, dict) and previous.get("source") == source and
            isinstance(previous.get("items"), list) and previous["items"] and isinstance(previous["items"][0], dict)):
        stats = previous["items"][0]
        history = stats.get("download_history")
        rows = history.copy() if isinstance(history, list) else []
        rows.append({"date": str(previous.get("generated_at", ""))[:10], "downloads": stats.get("downloads")})
        for row in rows:
            stamp = row.get("date") if isinstance(row, dict) else None
            if not isinstance(stamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
                continue
            try:
                day = date.fromisoformat(stamp)
            except ValueError:
                continue
            count = row.get("downloads")
            if today - timedelta(days=89) <= day <= today and type(count) is int and count >= 0:
                points[stamp] = count
    points[today.isoformat()] = downloads
    return [{"date": d, "downloads": n} for d, n in sorted(points.items())]
