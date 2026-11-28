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
    "scripts/plan-builds.py",
]


def has_current_artifact(version, arch):
    # Query one name at a time so an expired/missing sibling can be rebuilt alone.
    listing = subprocess.check_output([
        "gh", "api", "--method", "GET", "--paginate", "--slurp",
        f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts",
        "-f", f"name=linux-{version}-{arch}",
    ])
    for page in json.loads(listing):
        for artifact in page["artifacts"]:
            run = artifact.get("workflow_run") or {}
            if artifact["expired"] or run.get("head_branch") != os.environ["GITHUB_REF_NAME"]:
                continue
            sha = run.get("head_sha")
            if sha and subprocess.run([
                "git", "diff", "--quiet", sha, "HEAD", "--", *COMMON_INPUTS, CONFIGS[arch],
            ]).returncode == 0:
                return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("architecture", choices=["all", *RUNNERS])
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()
    jobs = []
    for arch, runner in RUNNERS.items():
        if args.architecture not in ("all", arch):
            continue
        if args.skip_existing and has_current_artifact(args.version, arch):
            continue
        jobs.append({"arch": arch, "runner": runner})
    print(json.dumps({"include": jobs}, separators=(",", ":")))


if __name__ == "__main__":
    main()
