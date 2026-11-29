"""Resolve native GHCR subjects from an authenticated toolchain build and measurement."""

import argparse
import json
import re
import subprocess
from pathlib import Path


def read_api(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", endpoint]))


def resolve(repository, run, arch, compiler, dest):
    repo = read_api(f"repos/{repository}")
    api = f"repos/{repository}/actions"
    build = read_api(f"{api}/runs/{run}")
    workflow = read_api(f"{api}/workflows/toolchains.yml")
    if (
        run <= 0
        or build["id"] != run
        or build["workflow_id"] != workflow["id"]
        or build["path"] != ".github/workflows/toolchains.yml"
        or build["conclusion"] != "success"
        or build["head_branch"] != repo["default_branch"]
        or build["repository"]["id"] != repo["id"]
        or build["head_repository"]["id"] != repo["id"]
    ):
        raise ValueError("Expected a successful official default-branch toolchain build")
    commit = build["head_sha"]
    if not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("Invalid toolchain build commit")
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], check=True)
    artifacts = read_api(f"{api}/runs/{run}/artifacts?per_page=100")["artifacts"]
    jobs = read_api(f"{api}/runs/{run}/attempts/{build['run_attempt']}/jobs?per_page=100")["jobs"]
    passed = {j["name"] for j in jobs if j["conclusion"] == "success"}
    required = {"index", f"build ({arch}, {compiler})", f"measure ({arch}, {compiler})"}
    if not required <= passed:
        raise ValueError("Missing native build, index or measurement")
    filename = f"{compiler}-{arch}.digest"
    name = "toolchain-digest-" + filename.removesuffix(".digest")
    matches = [
        a
        for a in artifacts
        if a["name"] == name
        and not a["expired"]
        and a["workflow_run"]["id"] == run
        and a["workflow_run"]["head_sha"] == commit
        and 0 < a["size_in_bytes"] < 65536
    ]
    if len(matches) != 1:
        raise ValueError("Missing a unique live toolchain digest artifact")
    item = matches[0]
    subprocess.run(
        ["bash", "scripts/trusted-artifact.sh", "unzip", str(item["id"]), item["digest"], dest], check=True
    )
    digest = (dest / filename).read_text().strip()
    if not re.fullmatch("sha256:[a-f0-9]{64}", digest):
        raise ValueError("Invalid OCI manifest digest")
    return f"ghcr.io/{repository.lower()}-toolchain-{compiler}@{digest}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("run", type=int)
    parser.add_argument("arch", choices=["amd64", "arm64"])
    parser.add_argument("compiler", choices=["gcc", "clang"])
    parser.add_argument("dest", type=Path)
    print(resolve(**vars(parser.parse_args())))
