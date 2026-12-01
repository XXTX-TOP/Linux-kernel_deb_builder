"""Select immutable native kernel uploads using their successful validation job and receipt."""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

VERSION = r"[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:-rc[1-9][0-9]*)?"
ATTEMPT = r"(?:-attempt-([1-9][0-9]*))?"
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
LABEL = {"amd64": "ubuntu-24.04", "arm64": "ubuntu-24.04-arm"}


class NoArtifact(ValueError):
    """No available upload has a successful matching validation attempt."""


def matching(rows, arch, profile, version=None):
    if arch not in LABEL or profile not in {"generic", "minimal", "balanced"}:
        raise ValueError("Invalid native architecture or profile")
    pattern = re.compile(r"linux-(" + VERSION + ")-" + arch + ("" if profile == "generic" else "-" + profile) + ATTEMPT)
    for row in rows:
        match = pattern.fullmatch(row["name"])
        if match and not row["expired"] and (not version or version == match[1]):
            if match[2] == "1":
                raise ValueError("Attempt 1 must use the original artifact name")
            yield row, match[1], int(match[2]) if match[2] else None


def named(pages, arch, profile):
    """Offline inspection for the historical bench-input artifact CLI; production also checks jobs."""
    rows = [a for page in pages for a in page["artifacts"]]
    matches = list(matching(rows, arch, profile))
    if len({v for _, v, _ in matches}) != 1:
        raise NoArtifact("Expected exactly one kernel version")
    latest = max(n or 1 for _, _, n in matches)
    available = [row for row, _, n in matches if (n or 1) == latest]
    if len(available) != 1 or not DIGEST.fullmatch(available[0].get("digest") or ""):
        raise ValueError("Missing digest or ambiguous artifact attempt")
    return available[0]


def in_job(row, job):
    # GitHub uses UTC timestamps, with optional fractional seconds. Compare whole seconds.
    start, end, created = (str(x or "")[:19] for x in (job.get("started_at"), job.get("completed_at"), row.get("created_at")))
    return bool(start and end and created and start <= created <= end)


def gh(path):
    return json.loads(subprocess.check_output(["gh", "api", path], timeout=90))


def pages(path, key):
    data = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp", path], timeout=120))
    return [row for page in data for row in page[key]]


def receipt_json(repo, artifact):
    size = artifact.get("size_in_bytes", artifact.get("size", 0))
    if not 0 < size <= 256 * 1024 or not DIGEST.fullmatch(artifact.get("digest") or ""):
        raise ValueError("Invalid validation receipt size or digest")
    data = subprocess.check_output(["gh", "api", f"repos/{repo}/actions/artifacts/{int(artifact['id'])}/zip"], timeout=90)
    if len(data) != size or "sha256:" + hashlib.sha256(data).hexdigest() != artifact["digest"]:
        raise ValueError("Receipt download differs from the GitHub artifact digest")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename != "build-provenance.json" or members[0].file_size > 512 * 1024:
            raise ValueError("Invalid validation receipt ZIP")
        return json.loads(archive.read(members[0]))


@dataclass
class RunIndex:
    repository: str
    run_id: int
    sha: str
    max_attempt: int
    artifacts: list
    jobs: list
    loader: object = receipt_json
    receipts: dict = field(default_factory=dict)

    @classmethod
    def fetch(cls, repository, run_id, sha=None, max_attempt=None):
        path = f"repos/{repository}/actions/runs/{int(run_id)}"
        run = gh(path)
        if (run["id"] != int(run_id) or run["repository"]["full_name"].lower() != repository.lower()
                or run["head_repository"]["id"] != run["repository"]["id"] or (sha and run["head_sha"] != sha)):
            raise ValueError("Native run repository or commit mismatch")
        ceiling = int(run["run_attempt"])
        if max_attempt is not None and not 1 <= max_attempt <= ceiling:
            raise ValueError("Invalid requested attempt ceiling")
        return cls(repository, run["id"], run["head_sha"], ceiling if max_attempt is None else max_attempt,
                   pages(path+"/artifacts?per_page=100", "artifacts"), pages(path+"/jobs?filter=all&per_page=100", "jobs"))

    def matching_attempts(self, arch, profile, version):
        matches = []
        for row, v, explicit in matching(self.artifacts, arch, profile, version):
            if explicit and explicit > self.max_attempt:
                continue
            origin = row.get("workflow_run")
            if origin and (origin["id"] != self.run_id or origin["head_sha"] != self.sha
                           or origin["head_repository_id"] != origin["repository_id"]):
                raise ValueError("Artifact has an unexpected run origin")
            jobs = [j for j in self.jobs if j["name"].split(" / ")[-1] == f"Validate {v} · {arch}"
                    and j["conclusion"] == "success" and j["head_sha"] == self.sha and LABEL[arch] in j["labels"]
                    and 0 < j["run_attempt"] <= self.max_attempt and (not explicit or explicit == j["run_attempt"])
                    and in_job(row, j)]
            if jobs:
                attempts = {j["run_attempt"] for j in jobs}
                if len(attempts) > 1:
                    # GitHub copies a successful, untouched matrix job into the new attempt
                    # with a new ID but the exact original execution timestamps.
                    if len({(j["started_at"], j["completed_at"]) for j in jobs}) != 1:
                        raise ValueError("Overlapping validation attempts")
                    jobs = [j for j in jobs if j["run_attempt"] == min(attempts)]
                matches.append((min(attempts), row, v, jobs, explicit))
        return matches

    def select(self, arch, profile, version=None):
        matches = self.matching_attempts(arch, profile, version)
        if not matches:
            raise NoArtifact(f"No successful, unexpired {version or 'kernel'} {arch}/{profile} upload")
        if len({item[2] for item in matches}) != 1:
            raise ValueError("The run produced multiple upstream versions for this target")
        attempt = max(item[0] for item in matches)
        current = [item for item in matches if item[0] == attempt]
        if len(current) != 1:
            raise ValueError("Ambiguous uploads for a single target attempt")
        _, row, v, jobs, explicit = current[0]
        if not isinstance(row.get("id"), int) or row["id"] <= 0 or not DIGEST.fullmatch(row.get("digest") or ""):
            raise ValueError("Validated upload lacks a GitHub ID or digest")
        name = f"provenance-{arch}-{profile}-{self.run_id}-{attempt}"
        receipts = [a for a in self.artifacts if a["name"] == name]
        validate_id = jobs[0]["id"]
        if receipts:
            if len(receipts) != 1 or receipts[0]["expired"]:
                raise ValueError("Native run has an expired or ambiguous validation receipt")
            rid = receipts[0]["id"]
            if rid not in self.receipts:
                self.receipts[rid] = self.loader(self.repository, receipts[0])
            proof = self.receipts[rid]
            asset = proof["artifacts"]["validated"]
            validate_id = proof["jobs"]["validate"]["id"]
            if (proof["schema_version"] != 1 or proof["repository"].lower() != self.repository.lower()
                    or (proof["run_id"], proof["run_attempt"], proof["run_commit"]) != (self.run_id, attempt, self.sha)
                    or (proof["arch"], proof["profile"], proof["version"]) != (arch, profile, v)
                    or proof["jobs"]["validate"]["attempt"] != attempt
                    or proof["jobs"]["validate"]["id"] not in {j["id"] for j in jobs}
                    or (asset["id"], asset["digest"], asset["name"]) != (row["id"], row["digest"], row["name"])):
                raise ValueError("Receipt does not bind this artifact to its successful native validation job")
        elif explicit or len(jobs) != 1:
            raise ValueError("An attempt-qualified artifact requires its validation receipt")
        return dict(row, attempt=attempt, kernel_version=v, validation_job_id=validate_id)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True, type=int)
    p.add_argument("--sha", required=True)
    p.add_argument("--attempt", type=int)
    p.add_argument("--version")
    p.add_argument("--arch", required=True, choices=LABEL)
    p.add_argument("--profile", required=True, choices=["generic", "balanced", "minimal"])
    p.add_argument("--unpack", type=Path)
    args = p.parse_args()
    index = RunIndex.fetch(os.environ["GITHUB_REPOSITORY"], args.run_id, args.sha, args.attempt)
    row = index.select(args.arch, args.profile, args.version)
    if args.unpack:
        subprocess.run(["bash", Path(__file__).with_name("trusted-artifact.sh"), "unzip", str(row["id"]),
                        row["digest"], args.unpack], check=True)
    print(json.dumps(row))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        sys.exit(f"Invalid native artifact: {exc}")
