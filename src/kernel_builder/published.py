"""Authenticate a published revision before choosing which architectures to reuse."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import sys
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

ARCHITECTURES = ("amd64", "arm64")


def fetch_public_asset(url: str, destination: Path, limit: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["curl", "--disable", "--proto", "=https", "--proto-redir", "=https",
                                 "--fail", "--silent", "--show-error", "--location", "--retry", "3",
                                 "--connect-timeout", "15", "--max-time", "300", "--max-filesize", str(limit),
                                 "--output", str(destination), "--write-out", "%{http_code}", url],
                                stdout=subprocess.PIPE, text=True)


def download_records(repository: str, tag: str, directory: Path, names: list[str]) -> None:
    """Fetch exact assets without consuming an API read for each public download."""
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository) or not re.fullmatch(
            r"kernel-v[0-9]+\.[0-9]+(?:\.[0-9]+)?-r[1-9][0-9]*", tag):
        raise ValueError("Invalid release coordinates")
    for name in names:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+~-]*", name):
            raise ValueError("Expected an exact release asset filename")
        limit = 1024**3 if name.endswith(".deb") else 4*1024**2
        url = f"https://github.com/{repository}/releases/download/{tag}/{quote(name, safe='')}"
        result = fetch_public_asset(url, directory / name, limit)
        if result.returncode and result.stdout == "618":
            # Expired signed CDN redirects may persist in an intermediary cache.
            result = fetch_public_asset(f"{url}?refresh={time.time_ns()}", directory / name, limit)
        if result.returncode and result.stdout == "404" and subprocess.check_output(
            ["gh", "repo", "view", repository, "--json", "visibility", "--jq", ".visibility"], text=True
        ).strip() in {"PRIVATE", "INTERNAL"}:
            subprocess.run(["gh", "release", "download", tag, "--repo", repository, "--dir", str(directory),
                            "--clobber", "--pattern", name], check=True)
        else:
            result.check_returncode()


def tag_commit(tag: str) -> Optional[str]:
    """Peel a lightweight or annotated tag to its commit in the fetched repository."""
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}"],
        capture_output=True, text=True,
    )
    value = result.stdout.strip()
    return value if result.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", value) else None


def verified_index(root: Path, version: str, revision: str, commit: str) -> dict[str, str]:
    """Bind signed digests and native build records to this exact revision and tag."""
    sums = {}
    for line in (root / "SHA256SUMS").read_text().splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9._+~-]+)", line)
        if not match or match[2] in sums:
            return {}
        sums[match[2]] = match[1]
    required = {"Packages", "Packages.gz", "Release", "Release.gpg", "InRelease",
                "xxtx-linux-kernel.gpg", f"xkernel_{version}-{revision}_all.deb"}
    for arch in ARCHITECTURES:
        name = f"build-info-{arch}.json"
        record = (root / name).read_bytes()
        if hashlib.sha256(record).hexdigest() != sums.get(name):
            return {}
        info = json.loads(record)
        if (info.get("arch") != arch or info.get("version") != version
                or info.get("tested_commit") != commit or info.get("profile") != "generic"
                or info.get("qemu_boot_passed") is not True or info.get("compatibility_passed") is not True):
            return {}
        krel = info.get("kernelrelease", "")
        deb = info.get("deb_version", "")
        if not re.fullmatch(r"[0-9][a-zA-Z0-9.+~-]+", krel) or not re.fullmatch(re.escape(version) + r"-[1-9][0-9]*", deb):
            return {}
        required.update({name, f"kernel-{arch}.config", f"features-{arch}.tsv",
                         f"boot-{arch}.log", f"compatibility-{arch}.log",
                         f"linux-xxtxtop-desktop_{version}-{revision}_{arch}.deb",
                         f"linux-image-{krel}_{deb}_{arch}.deb", f"linux-headers-{krel}_{deb}_{arch}.deb"})
    if not required <= sums.keys():
        return {}
    for name in ("SHA256SUMS.sig", "SHA256SUMS"):
        sums[name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    return sums


def signed_assets(item: dict[str, Any], version: str, revision: str, commit: str, repository: str) -> set[str]:
    """Verify the project signature and compare every published GitHub asset digest."""
    assets = {a["name"]: a.get("digest") for a in item["assets"] if a["state"] == "uploaded" and a["size"] > 0}
    records = ["SHA256SUMS", "SHA256SUMS.sig", *(f"build-info-{arch}.json" for arch in ARCHITECTURES)]
    if not assets.keys() >= set(records):
        return set()
    key = Path(__file__).resolve().parents[2] / "keys/release.asc"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        download_records(repository, item["tag_name"], root, records)
        ring = root / "key.gpg"
        subprocess.run(["gpg", "--homedir", directory, "--dearmor", "--output", str(ring), str(key)], check=True)
        subprocess.run(["gpgv", "--keyring", str(ring), "SHA256SUMS.sig", "SHA256SUMS"], cwd=root, check=True)
        sums = verified_index(root, version, revision, commit)
    if sums.keys() != assets.keys() or any(assets[n] != f"sha256:{digest}" for n, digest in sums.items()):
        return set()
    return set(sums)


def find_release(version: str) -> tuple[Optional[str], Optional[str], set[str]]:
    """Return the newest fully published, verified revision of an upstream version."""
    repository = os.environ["GITHUB_REPOSITORY"]
    pages = json.loads(subprocess.check_output([
        "gh", "api", "--paginate", "--slurp", f"repos/{repository}/releases?per_page=100",
    ]))
    candidates = []
    for page in pages:
        for item in page:
            if item["draft"] or item["prerelease"]:
                continue
            match = re.fullmatch(rf"kernel-v{re.escape(version)}-r([1-9][0-9]*)", item["tag_name"])
            if match:
                candidates.append((int(match[1]), item))
    for revision, item in sorted(candidates, key=lambda candidate: candidate[0], reverse=True):
        commit = tag_commit(item["tag_name"])
        if commit:
            assets = signed_assets(item, version, str(revision), commit, repository)
            if assets:
                return item["tag_name"], commit, assets
    return None, None, set()


if __name__ == "__main__":
    download_records(sys.argv[1], sys.argv[2], Path(sys.argv[3]), sys.argv[4:])
