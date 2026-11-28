#!/usr/bin/env python3
"""Emit the GitHub Actions matrix for one resolved kernel.org release."""

import argparse
import json
import os
import subprocess

RUNNERS = {"amd64": "ubuntu-24.04", "arm64": "ubuntu-24.04-arm"}
CONFIGS = {"amd64": "config", "arm64": "config-x/arm64/desktop.config"}
COMMON_INPUTS = [
    ".github/workflows/build.yml",
    "build_action.sh",
    "config_setup.sh",
    "get-newest-version.py",
    "scripts",
    "packaging",
    "keys/release.asc",
]


def has_current_release(version):
    # Only complete, public distributions satisfy the daily check. A failed
    # publication or a partial build must retry both arches with one revision.
    listing = subprocess.check_output([
        "gh", "api", "--method", "GET", f"repos/{os.environ['GITHUB_REPOSITORY']}/releases",
        "-F", "per_page=100",
    ])
    for release in json.loads(listing):
        if release["draft"] or release["prerelease"]:
            continue
        if not release["tag_name"].startswith(f"kernel-v{version}-r"):
            continue
        assets = {asset["name"] for asset in release["assets"] if asset["state"] == "uploaded"}
        required = {"InRelease", "SHA256SUMS.sig", "build-info-amd64.json", "build-info-arm64.json"}
        if required <= assets and subprocess.run([
            "git", "diff", "--quiet", release["target_commitish"], "HEAD", "--",
            *COMMON_INPUTS, *CONFIGS.values(),
        ]).returncode == 0:
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("architecture", choices=["all", *RUNNERS])
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()
    if args.skip_existing and has_current_release(args.version):
        print('{"include":[]}')
        return
    jobs = []
    for arch, runner in RUNNERS.items():
        if args.architecture not in ("all", arch):
            continue
        jobs.append({"arch": arch, "runner": runner})
    print(json.dumps({"include": jobs}, separators=(",", ":")))


if __name__ == "__main__":
    main()
