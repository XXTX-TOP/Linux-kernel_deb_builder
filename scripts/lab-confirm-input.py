#!/usr/bin/env python3
"""Accept only an observed and repeatable jobs recommendation from this repository's Lab."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

from center_records import selected_members


def api(repo, path):
    return json.loads(subprocess.check_output(["gh", "api", "repos/" + repo + path], timeout=45))


def production_setting(dimension, value):
    if dimension == "jobs" and value in ("4", "5", "6", "8"):
        return "BUILD_JOBS", value
    if dimension == "cache-size" and value in ("1G", "2G", "3G"):
        return "CCACHE_MAXSIZE", value
    if dimension == "cache" and value in ("disabled", "cold", "warm"):
        return "USE_CCACHE", "false" if value == "disabled" else "true"
    if dimension == "package-format":
        return {"xz": ("DEB_COMPRESSION", "compact"), "zstd": ("DEB_COMPRESSION", "balanced")}.get(value)
    profiles = {("xz", "3"): "compatible", ("xz", "6"): "compact", ("zstd", "3"): "fast", ("zstd", "6"): "balanced"}
    if dimension.startswith("package-level-") and (dimension[14:], value) in profiles:
        return "DEB_COMPRESSION", profiles[(dimension[14:], value)]
    return None


def recommendation(report, run, digest):
    choices = []
    for r in report["recommendations"]:
        setting = production_setting(r["dimension"], r["setting"])
        median, baseline = r.get("median_seconds"), r.get("next_median_seconds")
        if (r["status"] != "PASS" or not setting or type(median) not in (int, float)
                or type(baseline) not in (int, float) or not math.isfinite(baseline) or not 0 < median < baseline):
            continue
        improvement = 1 - median / baseline
        choices.append((improvement, setting, r["dimension"], r["setting"]))
    if choices:
        score, (key, value), dimension, setting = max(choices)
        return dict(key=key, value=value, dimension=dimension, setting=setting, observed_gain=score,
                    source=run["html_url"], digest=digest)
    return None


def candidate(run_id, arch, compiler, version):
    repo = os.environ["GITHUB_REPOSITORY"]
    meta = api(repo, "")
    run = api(repo, f"/actions/runs/{run_id}")
    if (run["path"] != ".github/workflows/build-benchmark.yml" or run["event"] != "workflow_dispatch" or
            run["head_branch"] != meta["default_branch"] or run["head_repository"]["id"] != meta["id"] or
            run["conclusion"] != "success" or run["id"] != run_id):
        raise ValueError("The candidate run is not a successful default-branch Lab from this repository")
    items = api(repo, f"/actions/runs/{run_id}/artifacts?per_page=100")["artifacts"]
    for profile in ("generic", "minimal"):
        name = f"lab-report-build-{arch}-{profile}-{compiler}-controlled"
        matches = [a for a in items if a["name"] == name and not a["expired"]]
        if not matches:
            continue
        if len(matches) != 1:
            raise ValueError("Ambiguous source report")
        item = matches[0]
        if not 0 < item["size_in_bytes"] <= 100_000_000 or not re.fullmatch(r"sha256:[0-9a-f]{64}", item.get("digest") or ""):
            raise ValueError("Invalid artifact size or digest")
        with tempfile.TemporaryDirectory() as tmp:
            blob = Path(tmp) / "report.zip"
            with blob.open("wb") as output:
                subprocess.run(["gh", "api", f"repos/{repo}/actions/artifacts/{item['id']}/zip"], stdout=output, check=True, timeout=300)
            with blob.open("rb") as stream:
                digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
            if blob.stat().st_size != item["size_in_bytes"] or digest != item["digest"]:
                raise ValueError("Lab archive digest mismatch")
            report = json.loads(selected_members(blob, {"report.json"})["report.json"])
        if ((report["suite"], report["arch"], report["profile"], report["compiler"], report["version"]) !=
                ("build-performance", arch, profile, compiler, version) or str(report["run_id"]) != str(run_id) or
                report["commit"] != run["head_sha"] or report["status"] != "PASS" or report["stage"] not in ("jobs", "demo", "cache", "cache-size", "packaging")):
            raise ValueError("Lab evidence identity mismatch")
        result = recommendation(report, run, digest)
        if result:
            return result
    return dict(key=None, source=run["html_url"], reason="No repeatable production-supported recommendation")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_id", type=int)
    p.add_argument("arch", choices=["amd64", "arm64"])
    p.add_argument("compiler", choices=["gcc", "clang"])
    p.add_argument("version")
    p.add_argument("output", type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(candidate(a.run_id, a.arch, a.compiler, a.version)) + "\n")
