#!/usr/bin/env python3
"""Plan native builds, reusing individually verified release packages when possible."""
import argparse
import json
import os
import re
import subprocess

RUNNERS = {"amd64": "ubuntu-24.04", "arm64": "ubuntu-24.04-arm"}
CONFIGS = {"amd64": "config", "arm64": "config-x/arm64/desktop.config"}
COMMON = [
    ".github/workflows/kernel.yml", ".github/actions", "build_action.sh", "config_setup.sh",
    "get-newest-version.py", "scripts/configure-kernel.sh", "scripts/verified-source.sh",
    "scripts/check-packages.sh", "scripts/audit-kconfig.py", "scripts/compat-container.sh", "scripts/boot-test.sh", "scripts/compat-test.sh",
    "scripts/validate-kernel.sh", "configs/common", "keys/release.asc",
]
DISTRIBUTION = [".github/workflows/build.yml", "packaging", "docs/xkernel.md"]


def unchanged(sha, paths):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        return False
    return subprocess.run(["git", "diff", "--quiet", sha, "HEAD", "--", *paths]).returncode == 0


def previous_release(version):
    listing = subprocess.check_output([
        "gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/releases?per_page=100",
    ])
    for item in json.loads(listing):
        if item["draft"] or item["prerelease"]:
            continue
        if re.fullmatch(rf"kernel-v{re.escape(version)}-r[0-9]+", item["tag_name"]):
            assets = {asset["name"] for asset in item["assets"] if asset["state"] == "uploaded"}
            if {"SHA256SUMS.sig", "InRelease"} <= assets:
                return item, assets
    return None, set()


def plan(version, architecture, incremental=False, before=None):
    prior, assets = previous_release(version) if incremental else (None, set())
    jobs = []
    for arch, runner in RUNNERS.items():
        if architecture not in ("all", arch):
            continue
        inputs = [*COMMON, CONFIGS[arch]]
        reuse = ""
        if prior and f"compatibility-{arch}.log" in assets and unchanged(prior["target_commitish"], inputs):
            reuse = prior["tag_name"]
        elif before and not incremental and unchanged(before, inputs):
            continue
        jobs.append({"arch": arch, "runner": runner, "reuse": reuse})
    if prior and jobs and all(job["reuse"] for job in jobs) and unchanged(prior["target_commitish"], DISTRIBUTION):
        return {"include": []}
    return {"include": jobs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("architecture", choices=["all", *RUNNERS])
    parser.add_argument("--incremental", action="store_true")
    parser.add_argument("--before")
    args = parser.parse_args()
    print(json.dumps(plan(args.version, args.architecture, args.incremental, args.before), separators=(",", ":")))
