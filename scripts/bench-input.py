#!/usr/bin/env python3
"""Validate benchmark input evidence and describe the comparison before QEMU runs."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kernel_builder.upstream import KernelRelease, LINUS, MAINTAINERS, SourceKind  # noqa: E402


def validated_artifact(pages, arch, profile):
    if profile not in {"generic", "balanced", "minimal"}:
        raise ValueError("Unknown kernel profile")
    suffix = "" if profile == "generic" else "-" + profile
    pattern = rf"linux-([0-9]+\.[0-9]+(?:\.[0-9]+)?(?:-rc[1-9][0-9]*)?)-{arch}{suffix}"
    matches = [a for page in pages for a in page["artifacts"]
               if not a["expired"] and re.fullmatch(pattern, a["name"])]
    if len(matches) != 1:
        raise ValueError("Expected one unexpired validated artifact for the requested architecture and profile")
    a = matches[0]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest", "")):
        raise ValueError("Artifact has no verifiable GitHub SHA-256")
    return a


def native_success(jobs, version, arch, sha):
    label = {"amd64": "ubuntu-24.04", "arm64": "ubuntu-24.04-arm"}[arch]
    return any(j["name"].split(" / ")[-1] == f"Validate {version} · {arch}"
               and j["head_sha"] == sha and j["conclusion"] == "success" and label in j["labels"]
               for page in jobs for j in page["jobs"])


def verify(info, version, arch, profile, boot_log, compatibility):
    if (info["version"], info["arch"], info["profile"]) != (version, arch, profile):
        raise ValueError("Build metadata does not match the selected version, architecture and profile")
    kind = KernelRelease(version, info["source"]).source_kind()
    if info["upstream_signer"] not in ({LINUS} if kind == SourceKind.GIT_TAG else MAINTAINERS):
        raise ValueError("Build record has an unapproved upstream signature identity")
    if info["qemu_boot_passed"] is not True or info["compatibility_passed"] is not True:
        raise ValueError("Both QEMU and native install tests must have passed")
    for field in ("commit", "tested_commit"):
        if not re.fullmatch(r"[0-9a-f]{40}", info[field]):
            raise ValueError(f"Invalid {field}")
    if not re.fullmatch(re.escape(version.replace("-rc", "~rc")) + r"-[1-9][0-9]*", info["deb_version"]):
        raise ValueError("Unexpected Debian package version")
    release = info["kernelrelease"]
    if not re.fullmatch(r"[0-9][a-zA-Z0-9.+~-]+", release):
        raise ValueError("Invalid kernelrelease")
    expected_machine = {"amd64": "x86_64", "arm64": "aarch64"}[arch]
    if f"XXTX_BOOT_OK {release} {expected_machine}" not in boot_log.splitlines():
        raise ValueError("Missing exact guest boot evidence")
    current = None
    passed = set()
    for line in compatibility.splitlines():
        if line.startswith("Testing "):
            m = re.fullmatch(r"Testing (debian:trixie-slim|ubuntu:24\.04) \(sha256:[a-f0-9]{64}\) on " + arch, line)
            current = m[1] if m else None
        if current and line == f"Install, initramfs, external module and purge passed: linux-image-{release} {info['deb_version']} ({arch})":
            passed.add(current)
    if passed != {"debian:trixie-slim", "ubuntu:24.04"}:
        raise ValueError("Missing matching Debian and Ubuntu installation results")


def check_pair(first, second, revisions=False):
    if first["version"] == second["version"] and not revisions:
        raise ValueError("Select two distinct upstream versions")
    if revisions and first["version"] == second["version"] and (
        first["benchmark_input"]["config_sha256"] != second["benchmark_input"]["config_sha256"]
        or first["benchmark_input"]["ref"] == second["benchmark_input"]["ref"]
    ):
        raise ValueError("Same-version comparisons require distinct releases with identical configured kernel inputs")
    for field in ("profile", "arch", "compiler"):
        if not first[field] or first[field] != second[field]:
            raise ValueError(f"Both inputs must have the same {field}")
    if any("-xxtxtop-custom" in record["kernelrelease"] for record in (first, second)):
        raise ValueError("A custom configuration has no comparable repository config identity")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="operation", required=True)
    a = sub.add_parser("artifact")
    a.add_argument("arch")
    a.add_argument("profile")
    a.add_argument("pages", type=Path)
    j = sub.add_parser("job")
    for name in ("version", "arch", "sha"):
        j.add_argument(name)
    v = sub.add_parser("verify")
    for name in ("version", "arch", "profile", "ref", "repository", "digest", "url"):
        v.add_argument(name)
    v.add_argument("record", type=Path)
    both = sub.add_parser("pair")
    both.add_argument("--release-revisions", action="store_true")
    both.add_argument("baseline", type=Path)
    both.add_argument("candidate", type=Path)
    a = p.parse_args()
    if a.operation == "artifact":
        print(json.dumps(validated_artifact(json.loads(a.pages.read_text()), a.arch, a.profile)))
    elif a.operation == "job":
        if not native_success(json.load(sys.stdin), a.version, a.arch, a.sha):
            raise ValueError("The producing run has no successful native validation job for this kernel")
    elif a.operation == "verify":
        info = json.loads(a.record.read_text())
        verify(info, a.version, a.arch, a.profile, Path("boot.log").read_text(errors="replace"),
               Path("compatibility.log").read_text(errors="replace"))
        info["benchmark_input"] = {"repository": a.repository, "ref": a.ref, "url": a.url, "digest": a.digest,
                                   "config_sha256": hashlib.sha256(Path("kernel.config").read_bytes()).hexdigest()}
        Path("input.json").write_text(json.dumps(info, indent=2) + "\n")
    elif a.operation == "pair":
        first, second = [json.loads(path.read_text()) for path in (a.baseline, a.candidate)]
        check_pair(first, second, a.release_revisions)
        arch = first["arch"]
        configs = ["config_setup.sh", "scripts/configure-kernel.sh", "configs/common"]
        if first["profile"] == "minimal":
            configs += ["configs/minimal/common.config", f"configs/minimal/{arch}.config"]
        else:
            configs += ["config" if arch == "amd64" else "config-x/arm64/desktop.config"]
        if first["profile"] == "balanced":
            configs += ["configs/balanced/common.config"]
        subprocess.run(["git", "-C", str(Path(__file__).resolve().parents[1]), "diff", "--quiet", first["commit"], second["commit"], "--", *configs], check=True)
        print("| Input | Kernel | Architecture / Profile | Build commit | Validated commit |")
        print("| --- | --- | --- | --- | --- |")
        for record in (first, second):
            source = record["benchmark_input"]
            print(f"| [{source['ref']}]({source['url']}) | {record['version']} | {arch} / {record['profile']} | "
                  f"`{record['commit']}` | `{record['tested_commit']}` |")
        print(f"\nCompiler: `{first['compiler']}`. Input digests and resolved config hashes accompany the results.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(f"Invalid benchmark input: {e}")
