#!/usr/bin/env python3
"""Classify terminal GitHub Actions failures from bounded, step-scoped evidence."""
import argparse
import json
import os
import re
import subprocess
import tempfile
from collections import deque
from datetime import datetime
from pathlib import Path

WORKFLOWS = {
    "ci.yml", "build.yml", "cross-kernel.yml", "build-benchmark.yml",
    "openwrt-build.yml", "immortalwrt.yml", "xolt-source.yml",
    "kernel-kunit.yml", "kernel-selftest.yml",
}
# These independently runnable leaf jobs have no signing or publication descendants.
LEAVES = {
    "ci.yml": (r"check", {"Install verified linters and secret scanner", "Install locked Python analysis tools"}),
    "cross-kernel.yml": (r"Cross compile, inspect and boot · (loong64|riscv64)",
                         {"Install Debian build, cross libc and emulator packages"}),
    "build-benchmark.yml": (r"Lab · (amd64|arm64) · .+", {"Install generic validation tools"}),
}
ADVICE = {
    "source-integrity": "Review the upstream signature, expected digest and pinned key.",
    "host-tools": "Inspect the runner tool or socket path and reuse verified build inputs after repair.",
    "disk": "Inspect filesystem usage and release unused runner storage before rebuilding.",
    "memory": "Check peak memory and reduce the next build’s parallelism.",
    "compiler": "Inspect the first compiler, linker or Kbuild diagnostic at the indicated file and line.",
    "qemu": "Inspect the serial log and emulator dependencies, then validate the existing package.",
    "test": "Inspect the failing TAP case or comparison against the baseline.",
    "apt-network": "Retry the signed package index or package download on a fresh runner.",
    "source-network": "Retry the verified upstream archive using its canonical source or approved mirror.",
    "registry-network": "Retry the digest-pinned pull after the registry recovers.",
    "network": "Retry the network-dependent setup step on a fresh runner.",
    "cache": "Continue with an empty compiler cache after checking its ownership and format.",
    "publication": "Inspect the failed publication step and recover its original verified artifact.",
    "cancelled": "Read the source run and its cancellation context.",
    "timeout": "Inspect the last completed phase and runner timeout.",
    "unknown": "Inspect the source job log before deciding how to proceed.",
}
TRANSIENT = {"network", "apt-network", "source-network", "registry-network"}
RULES = [
    ("source-integrity", r"BAD signature|checksum (mismatch|failed)|computed hash did not match|FAILED open or read|WARNING: \d+ computed checksum"),
    ("host-tools", r"gpg: (?:error running .*gpg-agent|can.t connect to the agent|failed to start agent)|File name too long"),
    ("disk", r"No space left on device|insufficient disk space"),
    ("memory", r"Out of memory: Killed process|oom-kill:|Cannot allocate memory|Killed signal terminated program cc1"),
    ("qemu", r"Kernel panic - not syncing|qemu-system-\S+: (?:failed|could not|couldn.t|invalid|unable)"),
    ("test", r"^\s*(?:#\s*)*not ok\s+\d+|performance regression detected"),
    ("compiler", r":(?:\d+:\s*(?:\d+:\s*)?)?(?:fatal )?error:|undefined reference to|ld\.lld: error:|No rule to make target"),
    ("cache", r"ccache: error:|Failed to (?:restore|deserialize) cache"),
]
NET = re.compile(r"Temporary failure resolving|Could not resolve (?:host|hostname)|Connection (?:timed out|reset by peer|refused)|Operation timed out|i/o timeout|(?:HTTP(?:/\S+)?[ :]+|returned error: |status code[:= ]+|\s)(?:429|50[0234]|52[0-4])(?:\s|$)", re.I)
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
STAMP = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?Z\s+")
LOC = re.compile(r"^([\w./+@-]+):(\d+):(?:(\d+):)?\s*(?:fatal )?(error|warning):\s*(.+)")
MAKE = re.compile(r"^make(?:\[\d+\])?: \*\*\* \[([^:\]]+):(\d+): ([^\]]+)\]")
FAILED = {"failure", "timed_out", "cancelled", "startup_failure", "action_required", "stale"}


def clean(value):
    value = ANSI.sub("", str(value))
    value = re.sub(r"https?://\S+|\b(?:[A-Za-z0-9_+/=.-]{32,})\b|\b(?:token|password|secret|authorization)\s*[:=]\s*\S+", "[redacted]", value, flags=re.I)
    return "".join(c for c in value if c.isprintable())[:180]


def diagnostic(line):
    match = LOC.match(line)
    if match:
        path, row, col, severity, msg = match.groups()
        return dict(tool="compiler", file=clean(path), line=int(row), column=int(col or 1), severity=severity, message=clean(msg))
    match = MAKE.match(line)
    if match:
        path, row, target = match.groups()
        return dict(tool="kbuild", file=clean(path), line=int(row), severity="error", message=clean(target))
    for tool, pattern in [
        ("linker", r"ld(?:\.lld)?: (?:error:|.*undefined reference to)"),
        ("checkpatch", r"^(?:ERROR|WARNING|CHECK):[A-Z_]+:"),
        ("tap", r"^\s*(?:#\s*)*not ok\s+\d+"),
        ("qemu", r"Kernel panic - not syncing|qemu-system-\S+: (?:failed|could not|unable)"),
        ("openwrt", r"ERROR: package/.+ failed to build|Cannot satisfy the following dependencies"),
    ]:
        if re.search(pattern, line, re.I):
            return dict(tool=tool, severity="warning" if line.startswith(("WARNING:", "CHECK:")) else "error", message=clean(line))
    return None


def scan_log(lines):
    signals, diagnostics, network = set(), [], []
    for line in lines:
        if line.startswith(("##[group]", "##[command]", "##[endgroup]")):
            continue
        line = line.removeprefix("##[error]").strip()
        for key, pattern in RULES:
            if re.search(pattern, line, re.I):
                signals.add(key)
        if NET.search(line) and len(network) < 12:
            network.append(line.lower())
        item = diagnostic(line)
        if item and item not in diagnostics and len(diagnostics) < 20:
            diagnostics.append(item)
    return signals, diagnostics, network


def diagnose(job, lines):
    step = next((s for s in job.get("steps", []) if s.get("conclusion") in FAILED), {})
    name = step.get("name", "")
    signals, diagnostics, network = scan_log(lines)
    result = job.get("conclusion")
    if result in ("cancelled", "timed_out"):
        category = "cancelled" if result == "cancelled" else "timeout"
    elif signals:
        category = next(key for key, _ in RULES if key in signals)
    elif re.search("publish|sign and upload|release assets", name, re.I):
        category = "publication"
    elif network:
        context = " ".join([name.lower(), *network])
        category = ("apt-network" if re.search(r"\bapt\b|debian\.org|ubuntu\.com", context) else
                    "source-network" if "kernel.org" in context else
                    "registry-network" if "ghcr.io" in context else "network")
    else:
        category = "compiler" if any(d["tool"] in ("kbuild", "linker", "openwrt") for d in diagnostics) else "unknown"
    return dict(job_id=job["id"], name=clean(job["name"]), conclusion=result, failed_step=clean(name),
                category=category, advice=ADVICE[category], diagnostics=diagnostics)


def workflow_name(run):
    path = run["path"]
    if path not in {".github/workflows/" + name for name in WORKFLOWS}:
        raise ValueError("unsupported source workflow")
    return path.rsplit("/", 1)[1]


def validate(run, repo, branch, run_id):
    if (run["id"] != run_id or run["repository"]["full_name"] != repo or
            (run.get("head_repository") or {}).get("full_name") != repo or run["head_branch"] != branch or
            run["status"] != "completed" or not re.fullmatch("[0-9a-f]{40}", run["head_sha"]) or
            run["event"] not in ("push", "workflow_dispatch", "schedule", "repository_dispatch")):
        raise ValueError("source must be a completed trusted default-branch run")
    return workflow_name(run)


def retry_candidate(run, failures):
    leaf = LEAVES.get(workflow_name(run))
    if (not leaf or run["event"] not in ("workflow_dispatch", "push") or run["conclusion"] != "failure" or
            run["run_attempt"] != 1 or len(failures) != 1):
        return None
    job = failures[0]
    if (re.fullmatch(leaf[0], job["name"]) and job["failed_step"] in leaf[1] and
            job["category"] in TRANSIENT and job["conclusion"] == "failure"):
        return job["job_id"]
    return None


def gh(path, payload=None, method=None):
    args = ["gh", "api", path]
    if method:
        args += ["--method", method]
    if payload is not None:
        args += ["--input", "-"]
    raw = subprocess.run(args, input=json.dumps(payload).encode() if payload is not None else None,
                         capture_output=True, check=True, timeout=35).stdout
    return json.loads(raw) if raw else None


def step_lines(base, job):
    step = next((s for s in job.get("steps", []) if s.get("conclusion") in FAILED), {})
    if not step.get("started_at") or not step.get("completed_at"):
        return [], "no-step-window"
    # Stream a bounded log tail to memory. Avoid downloading executable artifacts or following arbitrary URLs.
    start, end = (datetime.fromisoformat(step[k].replace("Z", "+00:00")).strftime("%Y-%m-%dT%H:%M:%S")
                  for k in ("started_at", "completed_at"))
    last = deque(maxlen=2400)
    # curl/gh can stream enormous build logs. Limit time, log bytes and individual records.
    with tempfile.TemporaryFile() as data:
        try:
            result = subprocess.run(["curl", "--silent", "--show-error", "--fail", "--location",
                                     "--max-time", "45", "--max-filesize", "67108864",
                                     "--header", "@-", f"https://api.github.com/{base}/actions/jobs/{job['id']}/logs"],
                                    input=("Authorization: Bearer " + os.environ["GH_TOKEN"] + "\n").encode(),
                                    stdout=data, stderr=subprocess.DEVNULL, timeout=50)
        except subprocess.TimeoutExpired:
            return [], "log-timeout"
        if result.returncode:
            return [], "log-unavailable-or-over-limit"
        data.seek(0)
        while True:
            raw = data.readline(16384)
            if not raw:
                break
            if not raw.endswith(b"\n"):
                while raw and not raw.endswith(b"\n"):
                    raw = data.readline(16384)
                continue
            line = ANSI.sub("", raw.decode("utf-8", "replace").rstrip())
            m = STAMP.match(line)
            if m and start <= m[1] <= end:
                last.append(line[m.end():])
    return last, "step-time-window"


def environment():
    repo, branch = os.environ["GITHUB_REPOSITORY"], os.environ["DEFAULT_BRANCH"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("invalid repository")
    return repo, branch, "repos/" + repo


def collect(run_id):
    repo, branch, base = environment()
    run = gh(f"{base}/actions/runs/{run_id}")
    workflow = validate(run, repo, branch, run_id)
    records = []
    for page in range(1, 9):
        batch = gh(f"{base}/actions/runs/{run_id}/attempts/{run['run_attempt']}/jobs?per_page=100&page={page}")
        for job in batch["jobs"]:
            if job["conclusion"] in FAILED:
                lines, scope = step_lines(base, job) if len(records) < 12 else ([], "log-budget")
                records.append(dict(diagnose(job, lines), evidence=scope))
        if len(batch["jobs"]) < 100:
            break
    else:
        raise ValueError("source job count exceeds diagnosis budget")
    return dict(schema_version=1, suite="actions-doctor", source_run_id=run_id, source_attempt=run["run_attempt"],
                workflow=workflow, commit=run["head_sha"], conclusion=run["conclusion"], jobs=records,
                status={"success": "PASS", "cancelled": "SKIP"}.get(run["conclusion"], "FAIL"),
                source_url=f"https://github.com/{repo}/actions/runs/{run_id}/attempts/{run['run_attempt']}",
                retry_job_id=retry_candidate(run, records))


def apply_retry(report):
    repo, branch, base = environment()
    run_id = report["source_run_id"]
    run = gh(f"{base}/actions/runs/{run_id}")
    if run["status"] != "completed" or run["run_attempt"] != report["source_attempt"]:
        return "Source already restarted"
    validate(run, repo, branch, run_id)
    target = retry_candidate(run, report["jobs"])
    if run["head_sha"] != report["commit"] or not target or target != report["retry_job_id"]:
        return "No eligible job"
    # Old revisions may have different downstream jobs or permissions. Require identical workflow definition.
    expected = subprocess.check_output(["git", "rev-parse", "HEAD:" + run["path"]], text=True).strip()
    original = gh(f"{base}/contents/{run['path']}?ref={run['head_sha']}")
    if expected != original["sha"]:
        return "Historical workflow differs from the reviewed leaf policy"
    job = gh(f"{base}/actions/jobs/{target}")
    if job["run_id"] != run_id or job["status"] != "completed" or job["conclusion"] != "failure":
        return "Job no longer eligible"
    gh(f"{base}/actions/jobs/{target}/rerun", method="POST")
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_run":
        receipt = dict(source_run_id=run_id, failed_attempt=run["run_attempt"], commit=run["head_sha"],
                       job_id=target, workflow=run["path"], doctor_run_id=int(os.environ["GITHUB_RUN_ID"]))
        Path("automatic-retry.json").write_text(json.dumps(receipt, indent=2)+"\n")
    return f"Requested one retry of job {target}"


def check(report):
    repo, branch, base = environment()
    run = gh(f"{base}/actions/runs/{report['source_run_id']}")
    if run["status"] != "completed" or run["run_attempt"] != report["source_attempt"]:
        return
    validate(run, repo, branch, report["source_run_id"])
    if run["head_sha"] != report["commit"] or run["conclusion"] != report["conclusion"]:
        raise ValueError("source identity changed")
    label = "XAO diagnosis / " + workflow_name(run)
    external = f"xao:{run['id']}:{run['run_attempt']}"
    categories = ", ".join(sorted({row["category"] for row in report["jobs"]})) or "none"
    # Diagnosis is advisory. The existing CI job owns the mandatory PR/merge-group verdict.
    payload = {"name": label, "head_sha": run["head_sha"], "external_id": external, "status": "completed",
               "conclusion": "neutral", "details_url": report["source_url"],
               "output": {"title": "Source workflow: " + run["conclusion"],
                          "summary": f"Run {run['id']}, attempt {run['run_attempt']}. Failure categories: {categories}."}}
    matches = gh(f"{base}/commits/{run['head_sha']}/check-runs?per_page=100")
    prior = next((r["id"] for r in matches["check_runs"] if r["external_id"] == external and
                  r["name"] == label and (r.get("app") or {}).get("slug") == "github-actions"), None)
    if prior:
        del payload["head_sha"]
        gh(f"{base}/check-runs/{prior}", payload, "PATCH")
    else:
        gh(f"{base}/check-runs", payload, "POST")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["diagnose", "retry", "check"])
    parser.add_argument("run_id", type=int)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    if args.run_id < 1:
        parser.error("invalid run id")
    if args.operation == "diagnose":
        report = collect(args.run_id)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
                print(f"[Source run {report['source_run_id']}, attempt {report['source_attempt']}]({report['source_url']})", file=summary)
                for row in report["jobs"]:
                    url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{args.run_id}/job/{row['job_id']}"
                    print(f"- [Job {row['job_id']}]({url}) · {row['category']} · {row['advice']}", file=summary)
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                print("eligible=" + str(bool(report["retry_job_id"])).lower(), file=output)
                print("attempt=" + str(report["source_attempt"]), file=output)
    else:
        report = json.loads(args.report.read_text())
        if report["source_run_id"] != args.run_id:
            raise ValueError("report/source run mismatch")
        if args.operation == "retry":
            print(apply_retry(report))
        else:
            check(report)


if __name__ == "__main__":
    main()
