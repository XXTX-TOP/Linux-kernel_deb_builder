#!/usr/bin/env python3
"""Reuse a verified, byte-identical LLVM training profile for a controlled BOLT pair."""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


def api(base, query):
    return json.loads(subprocess.check_output(["gh", "api", base + query], timeout=45))


def training_program(script):
    # The successful train branch exits before any candidate-only Ninja targets.
    boundary = b"\n    exit 0\nfi\n[[ $phase == build ]]\n"
    if script.count(boundary) != 1:
        raise ValueError("Cannot establish the training phase boundary")
    return script.split(boundary)[0] + boundary


def sha256(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def validate_header(log, arch, version):
    # The runner renders this group and the step environment before executing the training plan.
    # Legacy runs have no training-info.json. Require an explicitly requested exact version.
    groups = re.findall(r"##\[group\]Run result=\$\(python3 scripts/xolt/source-plan\.py[^\n]*\n(.*?)##\[endgroup\]", log, re.S)
    if len(groups) != 1:
        raise ValueError("ambiguous training plan header")
    values = dict(re.findall(r"^\S+Z   (ARCH|COMPONENT|SELECTED|EXACT): ([a-zA-Z0-9.-]+)$", groups[0], re.M))
    if (values.get("COMPONENT"), values.get("ARCH"), values.get("EXACT")) != ("clang", arch, version) or values.get("SELECTED") not in {"pgo", "pgo-lto", "pgo-lto-bolt", "default"}:
        raise ValueError("training plan identity mismatch")


def unpack(archive, out, expected):
    names = {"kernel.profdata", "profile.txt", "SHA256SUMS"}
    with zipfile.ZipFile(archive) as bundle:
        infos = bundle.infolist()
        actual = {i.filename for i in infos}
        if (actual not in (names, names | {"training-info.json"}) or len(infos) != len(actual) or
                any(i.flag_bits & 1 or i.file_size <= 0 or
                    i.file_size > (380_000_000 if i.filename == "kernel.profdata" else 32_768) for i in infos)):
            raise ValueError("unexpected profile archive entries or sizes")
        for info in infos:
            with bundle.open(info) as data, (out / info.filename).open("xb") as saved:
                shutil.copyfileobj(data, saved, length=1024 * 1024)
    sums = (out / "SHA256SUMS").read_text().splitlines()
    payloads = actual - {"SHA256SUMS"}
    if set(sums) != {sha256(out / name) + "  " + name for name in payloads} or len(sums) != len(payloads):
        raise ValueError("training profile checksum mismatch")
    if "training-info.json" in actual:
        manifest = json.loads((out / "training-info.json").read_text())
        if any(manifest.get(key) != val for key, val in expected.items()):
            raise ValueError("training manifest identity mismatch")
    return "training-info.json" in actual


def check_training_recipe(base, sha):
    paths = ["scripts/xolt/" + name for name in ("source-lock.json", "source-build.sh", "training-cc.sh",
             "source.Dockerfile", "source-plan.py", "source-fetch.sh", "source-runner.sh")]
    paths += [".github/actions/setup-kernel/install.sh", "scripts/verified-source.sh"]
    for path in paths:
        original = api(base, f"/contents/{path}?ref={sha}")
        if original["sha"] == subprocess.check_output(["git", "rev-parse", "HEAD:" + path], text=True).strip():
            continue
        if path == "scripts/xolt/source-build.sh":
            before = base64.b64decode("".join(original["content"].split()), validate=True)
            if training_program(before) == training_program(Path(path).read_bytes()):
                continue
        raise ValueError("training recipe or pinned sources have changed: " + path)


def recover(run_id, arch, version, out):
    if arch not in ("amd64", "arm64") or not re.fullmatch(r"\d+\.\d+(?:\.\d+)?(?:-rc\d+)?", version) or run_id < 1:
        raise ValueError("invalid training run, architecture or exact kernel version")
    repo = os.environ["GITHUB_REPOSITORY"]
    base = "repos/" + repo
    meta, run = api(base, ""), api(base, f"/actions/runs/{run_id}")
    sha = run["head_sha"]
    if (run["id"] != run_id or run["run_attempt"] != 1 or run["path"] != ".github/workflows/xolt-source.yml" or
            run["repository"]["id"] != meta["id"] or run["head_repository"]["id"] != meta["id"] or
            run["head_branch"] != meta["default_branch"] or
            run["event"] != "workflow_dispatch" or not re.fullmatch("[0-9a-f]{40}", sha)):
        raise ValueError("untrusted training workflow")
    if api(base, f"/compare/{sha}...{os.environ['GITHUB_SHA']}?per_page=1")["status"] not in ("ahead", "identical"):
        raise ValueError("Training commit is not an ancestor of this candidate")
    jobs = api(base, f"/actions/runs/{run_id}/attempts/1/jobs?per_page=100")["jobs"]
    plan = [j for j in jobs if j["name"] == "plan" and j["conclusion"] == "success"]
    train = [j for j in jobs if j["name"] == "train" and j["conclusion"] == "success" and
             any(s["name"] == "Compile instrumented Clang and train it against the verified Linux source" and
                 s["conclusion"] == "success" for s in j["steps"])]
    if len(plan) != 1 or len(train) != 1:
        raise ValueError("original training job has not completed successfully")
    check_training_recipe(base, sha)
    entries = api(base, f"/actions/runs/{run_id}/artifacts?per_page=100")["artifacts"]
    matches = [a for a in entries if a["name"] == f"xolt-compiler-profile-{arch}" and not a["expired"]]
    matches = [a for a in matches if a["workflow_run"]["id"] == run_id and
               a["workflow_run"]["head_sha"] == sha and a["workflow_run"]["repository_id"] == meta["id"] and
               a["workflow_run"].get("head_repository_id") == meta["id"]]
    if len(matches) != 1 or not 0 < matches[0]["size_in_bytes"] <= 380_050_000:
        raise ValueError("expected a single bounded training profile artifact")
    item = matches[0]
    expected = dict(schema_version=1, arch=arch, version=version, source_commit=sha, source_run_id=run_id)
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        archive = Path(tmp) / "bundle.zip"
        with archive.open("wb") as stream:
            subprocess.run(["gh", "api", f"{base}/actions/artifacts/{item['id']}/zip"], stdout=stream, check=True, timeout=180)
        if archive.stat().st_size != item["size_in_bytes"] or item["digest"] != "sha256:" + sha256(archive):
            raise ValueError("profile artifact size or digest mismatch")
        extracted = Path(tmp) / "profile"
        extracted.mkdir()
        if not unpack(archive, extracted, expected):
            log = subprocess.check_output(["gh", "api", "--allow-escape-sequences", f"{base}/actions/jobs/{plan[0]['id']}/logs"], timeout=45)
            if len(log) > 500_000:
                raise ValueError("unexpected size for training plan header")
            validate_header(log.decode("utf-8", "replace"), arch, version)
        proof = dict(expected, original_artifact_id=item["id"], original_artifact_digest=item["digest"],
                     profdata_sha256=sha256(extracted / "kernel.profdata"))
        (extracted / "reuse.json").write_text(json.dumps(proof, indent=2) + "\n")
        extracted.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", type=int)
    parser.add_argument("arch")
    parser.add_argument("version")
    parser.add_argument("out", type=Path)
    a = parser.parse_args()
    recover(a.run_id, a.arch, a.version, a.out)
