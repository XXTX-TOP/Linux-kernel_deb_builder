"""Resolve opt-in maintenance series and schedule missing native packages."""
import json
import os
from pathlib import Path
import re
import subprocess

tracks = json.loads(os.environ["TRACKS"])
if not isinstance(tracks, list) or len(tracks) > 8:
    raise SystemExit("KERNEL_TRACKS must be a JSON array of at most 8 channels")
jobs = []
for track in tracks:
    if track == "mainline":
        channel, series, args = "mainline", "", ["mainline"]
    elif isinstance(track, str) and re.fullmatch(r"[1-9][0-9]*\.[0-9]+", track):
        channel, series, args = "longterm", track, ["longterm", "--lts-series", track]
    else:
        raise SystemExit(f"Invalid maintenance track: {track!r}")
    version = subprocess.check_output(["python3", "get-newest-version.py", *args], text=True).split()[0]
    for arch in ("amd64", "arm64"):
        response = subprocess.check_output([
            "gh", "api", "--method", "GET", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts",
            "-f", f"name=linux-{version}-{arch}", "-F", "per_page=100",
        ])
        if any(not artifact["expired"] and (artifact.get("workflow_run") or {}).get("head_sha") == os.environ["GITHUB_SHA"]
               for artifact in json.loads(response)["artifacts"]):
            continue
        job = {"channel": channel, "series": series, "arch": arch}
        if job not in jobs:
            jobs.append(job)
with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
    print("matrix=" + json.dumps({"include": jobs}), file=output)
    print("build=" + str(bool(jobs)).lower(), file=output)
