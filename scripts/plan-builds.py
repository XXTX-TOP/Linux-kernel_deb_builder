#!/usr/bin/env python3
"""Plan native builds, reusing individually verified release packages when possible."""
import argparse
import json
from pathlib import Path
import sys
import re
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kernel_builder.published import find_release  # noqa: E402

RUNNERS = {"amd64": "ubuntu-24.04", "arm64": "ubuntu-24.04-arm"}
CONFIGS = {"amd64": "config", "arm64": "config-x/arm64/desktop.config"}
COMMON = [
    ".github/workflows/kernel.yml", ".github/workflows/kernel-native.yml", ".github/actions", "build_action.sh", "scripts/configured-release.sh", "config_setup.sh",
    "get-newest-version.py", "scripts/configure-kernel.sh", "scripts/kbuild-observe.py", "scripts/verified-source.sh",
    "src/kernel_builder/upstream.py", "schemas/build-info.schema.json", "scripts/boot-init.c", "scripts/check-packages.sh", "scripts/audit-kconfig.py", "scripts/compat-container.sh", "scripts/compat-toolchain.sh", "scripts/boot-test.sh", "scripts/compat-test.sh",
    "scripts/check-header-abi.py", "packaging/portable-host-tools.mk", "scripts/validate-kernel.sh", "configs/common", "keys/release.asc",
]
DISTRIBUTION = [".github/workflows/build.yml", ".github/workflows/kernel-selftest.yml", ".github/workflows/kernel-kunit.yml",
                "scripts/validated_artifacts.py", "scripts/bench-fetch.sh", "scripts/lab/guest*",
                "scripts/lab/compatibility.sh", "scripts/lab/distributions.txt", "scripts/lab/extended-images.tsv",
                "scripts/lab/input.sh", "scripts/lab/report.py", "scripts/lab/copy-binary.py", "scripts/lab/stage-*",
                "scripts/lab/kunit*", "packaging", "docs/xkernel.md",
                "src/kernel_builder/published.py", "scripts/reuse-release.sh", "scripts/plan-builds.py"]


def unchanged(sha, paths):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        return False
    return subprocess.run(["git", "diff", "--quiet", sha, "HEAD", "--", *paths]).returncode == 0


def plan(version, architecture, incremental=False, before=None):
    tag, commit, assets = find_release(version) if incremental else (None, None, set())
    jobs = []
    for arch, runner in RUNNERS.items():
        if architecture not in ("all", arch):
            continue
        inputs = [*COMMON, CONFIGS[arch]]
        reuse = ""
        if tag and commit and f"compatibility-{arch}.log" in assets and unchanged(commit, inputs):
            reuse = tag
        elif before and not incremental and unchanged(before, inputs):
            continue
        jobs.append({"arch": arch, "runner": runner, "reuse": reuse})
    if commit and jobs and all(job["reuse"] for job in jobs) and unchanged(commit, DISTRIBUTION):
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
