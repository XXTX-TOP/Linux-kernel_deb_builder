"""Find current public release channels whose manifest lacks the two verified SBOMs."""

import base64
import json
import re
import subprocess
import sys
from pathlib import Path

from release import TAG, release_file, sha

PREDICATES = {"https://spdx.dev/Document/v2.3", "https://cyclonedx.org/bom"}


def api(path, missing_ok=False):
    result = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if result.returncode and missing_ok and "(HTTP 404)" in result.stderr:
        return {"attestations": []}
    result.check_returncode()
    return json.loads(result.stdout)


def select(releases):
    current = {}
    for release in sorted(releases, key=lambda item: item["published_at"] or "", reverse=True):
        tag = release["tag_name"]
        if release["draft"] or not TAG.fullmatch(tag):
            continue
        names = {a["name"] for a in release["assets"]}
        family = tag.partition("-v")[0]
        if family == "openwrt":
            # Keep each target profile; the filename suffix identifies real device/architecture.
            devices = sorted(
                n.partition("-" + tag.split("-v")[1].split("-r")[0] + "-")[-1]
                for n in names
                if n.endswith("-combined-efi.img.gz")
            )
            if not devices:
                continue
            channel = family, tuple(devices)
        elif family == "openwrt-feed":
            channel = (
                family,
                tuple(sorted({n.rsplit(".", 1)[-1] for n in names if n.endswith((".apk", ".ipk"))})),
            )
        else:
            channel = family, ""
        current.setdefault(channel, release)
    return list(current.values())


def missing(repository, release, directory):
    tag = release["tag_name"]
    (catalog,) = [a for a in release["assets"] if a["name"] == "SHA256SUMS"]
    digest = catalog["digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Invalid public checksum catalog")
    metadata = api(f"repos/{repository}/attestations/{digest}?per_page=100", missing_ok=True)
    types = set()
    for record in metadata["attestations"]:
        encoded = record["bundle"]["dsseEnvelope"]["payload"]
        types.add(json.loads(base64.b64decode(encoded))["predicateType"])
    if not PREDICATES <= types:
        return True
    manifest = directory / "SHA256SUMS"
    url = f"https://github.com/{repository}/releases/download/{tag}/SHA256SUMS"
    release_file(url, manifest)
    if "sha256:" + sha(manifest) != digest:
        raise ValueError("Changed public release manifest")
    for predicate in sorted(PREDICATES):
        subprocess.run(
            [
                "gh",
                "attestation",
                "verify",
                manifest,
                "--repo",
                repository,
                "--predicate-type",
                predicate,
                "--signer-workflow",
                repository + "/.github/workflows/xktrust.yml",
                "--deny-self-hosted-runners",
            ],
            check=True,
            stdout=sys.stderr,
        )
    return False


def plan(repository, directory):
    recent = api(f"repos/{repository}/releases?per_page=50")
    runs = api(f"repos/{repository}/actions/workflows/xktrust.yml/runs?per_page=100")["workflow_runs"]
    active = {r["display_title"] for r in runs if r["status"] != "completed"}
    return [
        r["tag_name"]
        for r in select(recent)
        if "XKTRUST · " + r["tag_name"] not in active and missing(repository, r, directory)
    ][:4]


if __name__ == "__main__":
    print(json.dumps(plan(sys.argv[1], Path(sys.argv[2]))))
