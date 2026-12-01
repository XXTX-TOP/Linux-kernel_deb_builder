"""Collect a read-only boot receipt on a licensed UOS or Kylin desktop."""
import argparse
import hashlib
import json
import platform
import re
import runpy
import shlex
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
TRUST = runpy.run_path(str(PROJECT / "scripts/trust/release.py"))
FAMILIES = ("uos", "kylin")
digest = TRUST["sha"]


def desktop_identity(source, family):
    fields = {}
    for line in source.splitlines():
        name, _, value = line.partition("=")
        if name in {"ID", "NAME", "VERSION_ID", "PRETTY_NAME"}:
            words = shlex.split(value)
            if len(words) != 1 or name in fields:
                raise ValueError(f"Invalid os-release field {name}")
            fields[name] = words[0]
    if fields.get("ID") != family or not fields.get("VERSION_ID"):
        raise ValueError("Installed distribution identity or version does not match")
    return fields


def signed_identity(root, tag, arch, sums):
    match = re.fullmatch(r"kernel-v([0-9]+\.[0-9]+(?:\.[0-9]+)?)-r([1-9][0-9]*)", tag)
    if not match or arch not in ("amd64", "arm64"):
        raise ValueError("Invalid release tag or architecture")
    version, revision = match.groups()
    name = f"build-info-{arch}.json"
    if digest(root / name) != sums.get(name) or f"linux-xxtxtop-desktop_{version}-{revision}_{arch}.deb" not in sums:
        raise ValueError("Signed manifest does not identify this release and architecture")
    info = json.loads((root / name).read_bytes())
    if (info["version"], info["arch"], info["profile"]) != (version, arch, "generic"):
        raise ValueError("Signed kernel identity does not match")
    release, package_version = info["kernelrelease"], info["deb_version"]
    if not re.fullmatch(r"[0-9][a-zA-Z0-9.+_-]+", release):
        raise ValueError("Invalid signed kernelrelease")
    image = f"linux-image-{release}_{package_version}_{arch}.deb"
    if image not in sums or digest(root / image) != sums[image]:
        raise ValueError("Installed image input is absent from the verified manifest or differs from it")
    return info, root / image


def installed_image(path, release, output):
    with tempfile.TemporaryFile() as extracted:
        with subprocess.Popen(["dpkg-deb", "--fsys-tarfile", path], stdout=subprocess.PIPE) as deb:
            try:
                subprocess.run(["tar", "-xO", "-f", "-", "./boot/vmlinuz-" + release],
                               stdin=deb.stdout, stdout=extracted, check=True)
            finally:
                deb.stdout.close()
            if deb.wait():
                raise ValueError("Cannot read the signed package payload")
        extracted.seek(0)
        expected = hashlib.sha256()
        for block in iter(lambda: extracted.read(1024 * 1024), b""):
            expected.update(block)
    if expected.hexdigest() != digest(output):
        raise ValueError("The installed boot image differs from the project package")
    return expected.hexdigest()


def collect(root, tag, family):
    os_record = desktop_identity(Path("/etc/os-release").read_text(), family)
    if subprocess.run(["systemd-detect-virt", "--container", "--quiet"]).returncode != 1:
        raise ValueError("Run the collector in the installed system")
    fstype = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "/"], text=True).strip()
    if fstype not in {"ext4", "btrfs", "xfs", "f2fs", "erofs"}:
        raise ValueError("Expected an installed root filesystem")
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    with tempfile.TemporaryDirectory() as tmp:
        ring = Path(tmp, "project.gpg")
        subprocess.run(["gpg", "--batch", "--dearmor", "--output", ring, PROJECT / "keys/release.asc"], check=True)
        signer, = TRUST["verify_manifest_signature"](root, ring)
    sums = TRUST["signed_manifest"]((root / "SHA256SUMS").read_text())
    info, image = signed_identity(root, tag, arch, sums)
    release = platform.release()
    if release != info["kernelrelease"]:
        raise ValueError("The running kernel differs from the signed release")
    record = subprocess.check_output(["dpkg-query", "-W", "-f=${db:Status-Status} ${Version}",
                                      "linux-image-" + release], text=True)
    if record != "installed " + info["deb_version"]:
        raise ValueError("The local package database does not identify the signed revision")
    boot_digest = installed_image(image, release, Path("/boot", "vmlinuz-" + release))
    return dict(distribution=os_record, release_tag=tag, collected_at=datetime.now(timezone.utc).isoformat(),
                kernelrelease=release, architecture=arch, root_filesystem=fstype, package_version=info["deb_version"], boot_image_sha256=boot_digest,
                manifest_sha256=digest(root / "SHA256SUMS"), signer=signer)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family", choices=FAMILIES)
    p.add_argument("release_tag")
    p.add_argument("release_directory", type=Path)
    args = p.parse_args()
    print(json.dumps(collect(args.release_directory.resolve(), args.release_tag, args.family), indent=2, ensure_ascii=False))
