"""Select one successful official firmware producer and both digest-bound evidence artifacts."""

import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/xao"))
from github_api import api  # noqa: E402


def firmware_artifacts(read, endpoint, run_id, commit, repo):
    selected = {}
    wanted = {"openwrt-firmware": "firmware", "lab-report-openwrt": "lab"}
    page = 1
    while True:
        rows = read(f"{endpoint}/actions/runs/{run_id}/artifacts?per_page=100&page={page}")["artifacts"]
        for item in rows:
            if item["name"] not in wanted or item["expired"]:
                continue
            dest = wanted[item["name"]]
            if (
                dest in selected
                or item["workflow_run"]["id"] != run_id
                or item["workflow_run"]["head_sha"] != commit
                or item["workflow_run"]["repository_id"] != repo["id"]
                or item["workflow_run"]["head_repository_id"] != repo["id"]
                or not 0 < item["size_in_bytes"] <= 2 * 1024**3
                or item["id"] < 1
                or not re.fullmatch("sha256:[a-f0-9]{64}", item["digest"])
            ):
                raise ValueError("Ambiguous or untrusted firmware artifact")
            selected[dest] = {"id": item["id"], "digest": item["digest"]}
        if len(rows) < 100:
            break
        page += 1
    if selected.keys() != {"firmware", "lab"}:
        raise ValueError("Missing original firmware or same-run network evidence")
    return selected


def select(repository, run_id):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or run_id < 1:
        raise ValueError("Invalid firmware producer")
    wait_budget = int(os.environ.get("FIRMWARE_READ_WAIT_SECONDS", "420"))
    if not 1 <= wait_budget <= 3700:
        raise ValueError("Invalid read retry budget")
    deadline = time.monotonic() + wait_budget

    def read(path):
        return api(path, wait_budget=max(1, int(deadline - time.monotonic())))

    endpoint = "repos/" + repository
    repo = read(endpoint)
    flow = read(endpoint + "/actions/workflows/openwrt-build.yml")
    run = read(f"{endpoint}/actions/runs/{run_id}")
    commit = run["head_sha"]
    if (
        run["id"] != run_id
        or run["workflow_id"] != flow["id"]
        or run["path"] != ".github/workflows/openwrt-build.yml"
        or run["repository"]["id"] != repo["id"]
        or (run.get("head_repository") or {}).get("id") != repo["id"]
        or run["head_branch"] != repo["default_branch"]
        or run["event"] != "workflow_dispatch"
        or run["status"] != "completed"
        or run["conclusion"] != "success"
        or not re.fullmatch("[a-f0-9]{40}", commit)
    ):
        raise ValueError("Expected a successful native firmware build from this repository's default branch")
    selected = firmware_artifacts(read, endpoint, run_id, commit, repo)
    return {"commit": commit, "artifacts": selected}


if __name__ == "__main__":
    print(json.dumps(select(os.environ["GITHUB_REPOSITORY"], int(sys.argv[1]))))
