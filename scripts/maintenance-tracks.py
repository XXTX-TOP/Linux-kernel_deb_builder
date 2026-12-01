"""Resolve opt-in maintenance series and schedule missing native packages."""
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlencode

from validated_artifacts import NoArtifact, RunIndex, pages

tracks = json.loads(os.environ["TRACKS"])
if not isinstance(tracks, list) or len(tracks) > 8:
    raise SystemExit("KERNEL_TRACKS must be a JSON array of at most 8 channels")
def resolve_track(track):
    if track == "mainline":
        return "mainline", "", ["mainline"]
    if isinstance(track, str) and re.fullmatch(r"[1-9][0-9]*\.[0-9]+", track):
        return "longterm", track, ["longterm", "--lts-series", track]
    raise SystemExit(f"Invalid maintenance track: {track!r}")


selected = [resolve_track(track) for track in tracks]
repository = os.environ["GITHUB_REPOSITORY"]
head = os.environ["GITHUB_SHA"]
query = urlencode({"head_sha": head, "branch": os.environ["GITHUB_REF_NAME"], "status": "success", "per_page": 100})
producer_runs = [r for r in (pages(f"repos/{repository}/actions/runs?{query}", "workflow_runs") if selected else [])
                 if r["path"] in (".github/workflows/build.yml", ".github/workflows/maintenance.yml")
                 and r["event"] in ("push", "workflow_dispatch", "schedule") and r["head_sha"] == head
                 and r.get("head_repository") and r["head_repository"]["id"] == r["repository"]["id"]]
indexes = {}


def already_built(version, arch):
    for run in producer_runs:
        rid = run["id"]
        if rid not in indexes:
            indexes[rid] = RunIndex.fetch(repository, rid, head)
        try:
            indexes[rid].select(arch, "generic", version)
            return True
        except NoArtifact:
            continue
    return False


jobs = []
for channel, series, args in selected:
    version = subprocess.check_output(["python3", "get-newest-version.py", *args], text=True).split()[0]
    for arch in ("amd64", "arm64"):
        if already_built(version, arch):
            continue
        job = {"channel": channel, "series": series, "arch": arch}
        if job not in jobs:
            jobs.append(job)
with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
    print("matrix=" + json.dumps({"include": jobs}), file=output)
    print("build=" + str(bool(jobs)).lower(), file=output)
