"""Unpack build artifacts into a new directory and verify the producer's manifest."""
from email.parser import Parser
import hashlib
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
import zipfile


def safe_name(name):
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"Unsafe archive member: {name!r}")
    return path


def unpack_zip(archive, dest):
    dest.mkdir()
    with zipfile.ZipFile(archive) as source:
        seen = set()
        for item in source.infolist():
            name = safe_name(item.filename)
            if name in seen or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError(f"Duplicate or symlink ZIP entry: {name}")
            seen.add(name)
            source.extract(item, dest)


def check_digest(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as blob:
        for block in iter(lambda: blob.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Checksum mismatch: {path.name}")


def verify_legacy_debs(root, version, arch):
    # The GitHub-authenticated outer archive identifies this original build.
    # The enclosed Debian .changes manifest identifies the exact completed DEBs.
    changes = list(root.rglob("*.changes"))
    if len(changes) != 1:
        raise ValueError("Expected a single Debian .changes file in legacy diagnostics")
    folder = changes[0].parent
    fields = Parser().parsestr(changes[0].read_text(encoding="utf-8"))
    if fields.get_all("Version") != [version] or fields.get_all("Architecture") != [arch]:
        raise ValueError("Legacy .changes version or architecture differs from run")
    checksums = fields.get_all("Checksums-Sha256", [])
    if len(checksums) != 1:
        raise ValueError("Missing or ambiguous .changes SHA-256 table")
    verified = set()
    for line in checksums[0].strip().splitlines():
        match = re.fullmatch(r"\s*([0-9a-f]{64})\s+([0-9]+)\s+([A-Za-z0-9._+~-]+)", line)
        if not match:
            raise ValueError("Invalid .changes SHA-256 entry")
        digest, size, name = match.groups()
        if not name.endswith(".deb"):
            continue
        path = folder / name
        if path in verified or path.stat().st_size != int(size):
            raise ValueError(f"Duplicate or wrong-sized legacy package: {name}")
        check_digest(path, digest)
        verified.add(path)
    if not verified or verified != set(root.rglob("*.deb")):
        raise ValueError(".changes must cover all recovered binary packages")
    return folder


def verify_bundle(root):
    manifests = list(root.rglob("SHA256SUMS"))
    if len(manifests) != 1:
        raise ValueError("Expected one complete SHA256SUMS manifest")
    manifest = manifests[0]
    folder = manifest.parent
    verified = set()
    for line in manifest.read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](?:\./)?([A-Za-z0-9._+~-]+)", line)
        if not match:
            raise ValueError("Unsupported checksum manifest entry")
        expected, name = match.groups()
        if name in {".", "..", "SHA256SUMS"} or name in verified:
            raise ValueError(f"Invalid checksum filename: {name}")
        check_digest(folder / name, expected)
        verified.add(name)
    files = {p for p in root.rglob("*") if p.is_file() and p != manifest}
    if not verified or files != {folder / name for name in verified}:
        raise ValueError("Unlisted files in artifact or empty checksum manifest")
    return folder


def unpack_staging(dest, stream):
    # Linux headers carry one intentional absolute symlink. Create it only
    # after extraction, so no subsequent archive entry can write through it.
    dest.mkdir()
    absolute_links = []
    seen = set()
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for item in archive:
            path = safe_name(item.name)
            if path in seen or path.parts[0] != "debian":
                raise ValueError(f"Unexpected staging path: {path}")
            seen.add(path)
            if len(path.parts) >= 2 and not re.fullmatch(r"linux-[a-z0-9.+~-]+", path.parts[1]):
                raise ValueError(f"Unexpected staging package: {path}")
            if item.issym() and item.linkname.startswith("/"):
                parts = path.parts
                if (len(parts) != 6 or parts[2:4] != ("lib", "modules") or parts[5] != "build"
                        or parts[1] != "linux-headers-" + parts[4] or item.linkname != "/usr/src/" + parts[1]):
                    raise ValueError(f"Unexpected absolute link: {path}")
                absolute_links.append((path, item.linkname))
                continue
            if "DEBIAN" in path.parts and not (item.isfile() or item.isdir()):
                raise ValueError(f"Unexpected maintainer metadata entry: {path}")
            if len(path.parts) < 3 and not item.isdir():
                raise ValueError(f"Expected staging directory: {path}")
            archive.extract(item, dest, filter="data")
    for path, target in absolute_links:
        parent = (dest / path).parent.resolve()
        if not parent.is_relative_to(dest.resolve()):
            raise ValueError(f"Escaping link parent: {path}")
        (parent / path.name).symlink_to(target)


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    if command == "zip":
        unpack_zip(Path(args[0]), Path(args[1]))
    elif command == "verify":
        print(verify_bundle(Path(args[0])))
    elif command == "legacy-debs":
        print(verify_legacy_debs(Path(args[0]), args[1], args[2]))
    elif command == "staging":
        unpack_staging(Path(args[0]), sys.stdin.buffer)
    else:
        raise SystemExit("Expected zip, verify, legacy-debs or staging")
