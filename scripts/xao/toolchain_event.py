"""Resolve native manifests from official producer attempts before scheduling or executing a retest."""
import argparse
import json
import re

from github_api import repo

PRODUCERS = {".github/workflows/toolchains.yml": "standard", ".github/workflows/xolt-source.yml": "xolt"}


def select(run, context, artifacts, jobs, arch="all", component="all"):
    family = PRODUCERS.get(run.get("path"))
    if (not family or run["status"] != "completed" or run["conclusion"] != "success" or
            run["head_branch"] != context["default_branch"] or run["repository"]["id"] != context["id"] or
            run["head_repository"]["id"] != context["id"] or not re.fullmatch("[a-f0-9]{40}", run["head_sha"]) or
            run["event"] not in (("workflow_dispatch",) if family == "xolt" else ("push", "workflow_dispatch"))):
        raise ValueError("Unsupported, unsuccessful or untrusted native image producer")
    if arch not in ("all", "amd64", "arm64") or component not in ("all", "gcc", "clang", "binutils"):
        raise ValueError("Invalid toolchain selector")
    pattern = (r"toolchain-digest-(gcc|clang)-(amd64|arm64)" if family == "standard"
               else r"lab-report-xolt-source-(gcc|clang|binutils)-(amd64|arm64)")
    passed = {j["name"] for j in jobs if j["conclusion"] == "success"}
    rows = {}
    for item in artifacts:
        match = re.fullmatch(pattern, item["name"])
        if not match or item["expired"]:
            continue
        origin = item["workflow_run"]
        if (origin["id"] != run["id"] or origin["head_sha"] != run["head_sha"] or
                origin["repository_id"] != context["id"] or origin["head_repository_id"] != context["id"] or
                not re.fullmatch(r"sha256:[a-f0-9]{64}", item["digest"] or "")):
            raise ValueError("Artifact record is not bound to the official native producer run")
        compiler, platform = match.groups()
        if arch not in ("all", platform) or component not in ("all", compiler):
            continue
        required = ({"index", f"build ({platform}, {compiler})", f"measure ({platform}, {compiler})"}
                    if family == "standard" else {"kernel", "promote"})
        if not required <= passed or (platform, compiler) in rows:
            raise ValueError("Native producer jobs or unique artifact evidence are missing")
        rows[platform, compiler] = dict(arch=platform, component=compiler, family=family, commit=run["head_sha"],
                                        attempt=run["run_attempt"], artifact_id=item["id"], artifact_digest=item["digest"])
    expected = {(a, c) for a in ("amd64", "arm64") for c in ("gcc", "clang")
                if arch in ("all", a) and component in ("all", c)}
    if not rows or (family == "standard" and set(rows) != expected) or (family == "xolt" and len(rows) != 1):
        raise ValueError("The requested native images were not uniquely produced in the selected run")
    return [rows[key] for key in sorted(rows)]


def resolve(run_id, arch, component, attempt=None):
    if not re.fullmatch(r"[1-9][0-9]{0,18}", str(run_id)):
        raise ValueError("Invalid source run ID")
    ctx = repo("")
    run = repo(f"/actions/runs/{run_id}")
    if (run["id"] != int(run_id) or run["path"] not in PRODUCERS or
            run["workflow_id"] != repo("/actions/workflows/" + run["path"].split("/")[-1])["id"] or
            (attempt is not None and str(run["run_attempt"]) != str(attempt))):
        raise ValueError("Producer workflow or source attempt changed")
    jobs = repo(f"/actions/runs/{run_id}/attempts/{run['run_attempt']}/jobs?per_page=100")
    artifacts = repo(f"/actions/runs/{run_id}/artifacts?per_page=100")
    if jobs["total_count"] > len(jobs["jobs"]) or artifacts["total_count"] > len(artifacts["artifacts"]):
        raise ValueError("Unexpected producer matrix size")
    return select(run, ctx, artifacts["artifacts"], jobs["jobs"], arch, component)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run", type=int)
    p.add_argument("arch")
    p.add_argument("component")
    p.add_argument("attempt", nargs="?", default="")
    a = p.parse_args()
    print(json.dumps({"include": resolve(a.run, a.arch, a.component, a.attempt or None)}, separators=(",", ":")))
