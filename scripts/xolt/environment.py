"""Run interleaved one-factor Kbuild comparisons on one native Actions runner."""
import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path


VARIANTS = {
    "T09": ("bookworm", "trixie"),
    "T10": ("ccache-cold", "ccache-warm", "sccache-cold", "sccache-warm"),
    "T11": ("overlay", "bind", "volume", "tmpfs"),
    "T12": ("bookworm", "trixie"),
    "T13": ("bookworm", "trixie"),
    "T14": ("generic", "native"),
    "T15": ("cold-gcc13", "cross-gcc14", "warm-gcc14", "control-gcc14"),
    "T16": ("replica-a", "replica-b"),
    "diagnostic": ("perf", "strace"),
}


def variants(suite, rep):
    choices = VARIANTS[suite]
    # Keep warm-cache dependency ordering within a pair. Alternate pair order.
    if suite == "T10" and rep % 2:
        return choices[2:] + choices[:2]
    if suite in ("T10", "T15") or rep % 2 == 0:
        return choices
    return tuple(reversed(choices))


def validate_objects(suite, details):
    if suite == "T16":
        for key in ("object_sha256", "disassembly_sha256", "host_make_sha256"):
            if len({item[key] for item in details}) != 1:
                raise ValueError(f"{key} differs across independent containers")
    if suite in ("T09", "T10", "T11", "T14"):
        if len({item["object_sha256"] for item in details}) != 1:
            raise ValueError("Changing the host-side setting changed the kernel object")


def validate(suite, rows):
    if any(row["status"] != "PASS" for row in rows):
        return
    details = [row["detail"] for row in rows]
    validate_objects(suite, details)
    if suite == "T15":
        candidate = [row["detail"]["object_sha256"] for row in rows if row["variant"] != "cold-gcc13"]
        if len(set(candidate)) != 1:
            raise ValueError("Cross-version caching changed generated GCC 14 code")
    if suite in ("T09", "T12", "T13"):
        key = {"T09": "make_version", "T12": "pahole_version", "T13": "binutils"}[suite]
        if len({item[key] for item in details}) != 2:
            raise ValueError(f"The selected {key} did not change")


def work_volume(cmd, variant, temp, label):
    volume = None
    if variant == "bind":
        directory = temp / (label + "-disk")
        directory.mkdir()
        cmd += ["-v", f"{directory}:/work"]
    elif variant == "volume":
        volume = subprocess.check_output(["docker", "volume", "create"], text=True).strip()
        cmd += ["-v", f"{volume}:/work"]
    elif variant == "tmpfs":
        cmd += ["--tmpfs", "/work:rw,exec,nosuid,nodev,mode=1777,size=1024m"]
    return volume


def cell(args, suite, variant, rep, temp, jobs):
    label = f"{suite}-{variant}-{rep + 1}"
    dest = args.output / label
    dest.mkdir()
    cache_name = variant
    if suite == "T10":
        cache_name = variant.split("-")[0]
    elif suite == "T15" and variant != "control-gcc14":
        cache_name = "cross"
    cache = temp / f"{suite}-cache-{cache_name}-{rep}"
    cache.mkdir(exist_ok=True)
    cmd = ["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
           "-e", "HOME=/tmp", "-e", "ARCH=" + args.arch, "-e", f"JOBS={jobs}",
           "-v", f"{args.source}:/source:ro", "-v", f"{args.repo}:/repo:ro",
           "-v", f"{args.inputs}:/inputs:ro", "-v", f"{dest}:/evidence", "-v", f"{cache}:/cache"]
    volume = work_volume(cmd, variant, temp, label) if suite == "T11" else None
    if suite == "diagnostic":
        if variant == "strace":
            cmd += ["--cap-add", "SYS_PTRACE"]
        else:
            # Only the counter collector needs this capability. The measured
            # builds and the tracing comparison continue as the unprivileged UID.
            cmd += ["--user", "0:0", "--cap-add", "PERFMON"]
    cmd += [args.image, "python3", "/repo/scripts/xolt/environment-cell.py", suite, variant]
    try:
        with (dest / "build.log").open("w") as log:
            proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        path = dest / "result.json"
        if proc.returncode or not path.exists():
            tail = (dest / "build.log").read_text(errors="replace")[-1200:]
            print(tail, file=sys.stderr)
            return {"status": "ERROR", "seconds": 0, "detail": tail}
        return json.loads(path.read_text())
    finally:
        if volume:
            subprocess.run(["docker", "volume", "rm", volume], check=True, stdout=subprocess.DEVNULL)


def summarize_samples(suite, observations):
    seconds = sum(row["seconds"] for row in observations)
    for state in ("ERROR", "FAIL", "SKIP"):
        incomplete = next((row for row in observations if row["status"] == state), None)
        if incomplete:
            return dict(name=suite, status=state, seconds=seconds, detail=str(incomplete["detail"])), {}
    if not observations or any(row["status"] != "PASS" for row in observations):
        raise ValueError("Missing or invalid benchmark observation")
    try:
        validate(suite, observations)
    except ValueError as exc:
        return dict(name=suite, status="ERROR", seconds=seconds, detail=str(exc)), {}
    medians = {variant: statistics.median(row["seconds"] for row in observations if row["variant"] == variant)
               for variant in VARIANTS[suite]}
    return dict(name=suite, status="PASS", seconds=seconds, detail=json.dumps(medians)), medians


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "inputs", "source", "output"):
        parser.add_argument("--" + name, required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--arch", required=True, choices=("amd64", "arm64"))
    parser.add_argument("--profile", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--suite", choices=["all", *VARIANTS], default="all")
    parser.add_argument("--repeat", type=int, choices=(2, 3, 5), default=3)
    args = parser.parse_args()
    jobs = min(4, len(os.sched_getaffinity(0)))
    args.output.mkdir(exist_ok=True)
    suites = list(VARIANTS) if args.suite == "all" else [args.suite]
    report = dict(schema_version=1, suite="xolt-environment", arch=args.arch, version=args.version,
                  profile=args.profile, compiler="GCC 14; T15 also uses GCC 13", baseline=None,
                  environment={"runner": os.getenv("ImageVersion"), "tool_image": args.image, "jobs": jobs,
                               "cpu": subprocess.check_output(["lscpu", "-J"], text=True),
                               "docker_storage": subprocess.check_output(["docker", "info", "--format", "{{.Driver}}"], text=True).strip()},
                  tests=[], observations=[], medians_seconds={})
    with tempfile.TemporaryDirectory() as temporary:
        for suite in suites:
            selected = []
            for repetition in range(1 if suite == "diagnostic" else args.repeat):
                for variant in variants(suite, repetition):
                    print(suite, variant, repetition + 1, flush=True)
                    result = cell(args, suite, variant, repetition, Path(temporary), jobs)
                    selected.append(dict(suite=suite, variant=variant, repetition=repetition + 1, **result))
            report["observations"].extend(selected)
            if suite == "diagnostic":
                for row in selected:
                    report["tests"].append(dict(name=row["variant"], status=row["status"], seconds=0,
                        detail=str(row["detail"])[:1400] if row["status"] != "PASS" else "Raw diagnostic trace stored; excluded from timings"))
            else:
                summary, medians = summarize_samples(suite, selected)
                report["medians_seconds"][suite] = medians
                report["tests"].append(summary)
            (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return any(row["status"] in ("ERROR", "FAIL") for row in report["tests"])


if __name__ == "__main__":
    raise SystemExit(main())
