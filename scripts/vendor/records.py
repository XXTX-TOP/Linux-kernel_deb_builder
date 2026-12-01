#!/usr/bin/env python3
"""Select an archive-backed kernel and compare downloaded objects with signed APT indexes."""
import argparse
import hashlib
import http.client
import json
import re
import subprocess
import sys
import ssl
from email.parser import Parser
from pathlib import Path
from urllib.parse import quote, urlsplit

PACKAGE = re.compile(r"[a-z0-9][a-z0-9+.-]+")
VERSION = re.compile(r"[0-9][a-zA-Z0-9.+~:-]*")


def paragraphs(text):
    return [Parser().parsestr(block.strip()) for block in text.split("\n\n") if block.strip()]


def apt(*args):
    return subprocess.check_output(["apt-cache", *args], text=True)


def candidates(target, arch, packages):
    if target.startswith("openkylin-"):
        pattern = r"linux-image-unsigned-(?:6\.6" if target == "openkylin-2" else r"linux-image-unsigned-(?:7\.0"
        pattern += r")\.[0-9]+-[0-9]+-generic"
    else:
        pattern = rf"linux-image-[0-9][0-9.]+-{arch}-desktop(?:-rolling|-hwe)?"
    return [p for p in packages if re.fullmatch(pattern, p)]


def valid_binary(row, name, arch):
    return (PACKAGE.fullmatch(name) and row.get("Package") == name and row.get("Architecture") == arch
            and VERSION.fullmatch(row.get("Version", "")) and re.fullmatch(r"[0-9a-f]{64}", row.get("SHA256", "")))


def binary(target, arch):
    names = candidates(target, arch, apt("pkgnames", "linux-image-").splitlines())
    if target.startswith("deepin-"):
        meta = f"linux-image-deepin-{arch}"
        records = paragraphs(apt("show", "--no-all-versions", meta))
        if len(records) != 1 or records[0]["Package"] != meta:
            raise ValueError("Expected the vendor's default kernel metapackage")
        dependencies = re.findall(r"\blinux-image-[a-zA-Z0-9.+~-]+", records[0].get("Depends", ""))
        names = [n for n in names if n in dependencies]
        if len(names) != 1:
            raise ValueError(f"Cannot resolve one native image from {meta}: {dependencies}")
        method = f"{meta}={records[0]['Version']}"
    else:
        method = "archive generic ABI in the selected openKylin release series"
    if not names:
        raise ValueError("No matching native binary kernel in the signed archive")
    rows = [r for r in paragraphs(apt("show", "--no-all-versions", *names))
            if r.get("Package") in names and valid_binary(r, r["Package"], arch)]
    winner = None
    for row in rows:
        if winner is None or subprocess.run(["dpkg", "--compare-versions", row["Version"], "gt", winner["Version"]]).returncode == 0:
            winner = row
    if not winner:
        raise ValueError("No native image with a SHA-256 record")
    source = re.fullmatch(r"([a-z0-9][a-z0-9.+-]*)(?: \(([^)]+)\))?", winner.get("Source", winner["Package"]))
    if not source or not VERSION.fullmatch(source[2] or winner["Version"]):
        raise ValueError("Malformed Debian source identity")
    release = winner["Package"].removeprefix("linux-image-").removeprefix("unsigned-")
    return {"binary": winner["Package"], "binary_version": winner["Version"], "binary_sha256": winner["SHA256"],
            "source_package": source[1], "source_version": source[2] or winner["Version"], "kernelrelease": release,
            "selection": method, "source_status": "unresolved"}


def binary_location(text, name, version, arch):
    rows = {(r["Filename"], r["SHA256"]) for r in paragraphs(text)
            if valid_binary(r, name, arch) and r["Version"] == version and r.get("Filename")}
    if len(rows) != 1:
        raise ValueError("Cannot resolve one signed binary package location")
    filename, digest = rows.pop()
    if not re.fullmatch(r"pool/(?:[A-Za-z0-9_+~-]+/)+[A-Za-z0-9_.+~%-]+\.deb", filename):
        raise ValueError("Invalid binary archive location")
    return filename, digest


def source_files(records, source, version):
    matches = []
    for row in paragraphs(records):
        if row.get("Package") != source or row.get("Version") != version:
            continue
        files = {}
        for line in (row.get("Checksums-Sha256") or "").splitlines():
            if not line.strip():
                continue
            digest, size, name = line.split()
            if not re.fullmatch(r"[0-9a-f]{64}", digest) or not size.isdecimal() or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+~-]*", name) or name in files:
                raise ValueError("Invalid source archive checksums")
            files[name] = {"sha256": digest, "size": int(size)}
        if sum(n.endswith(".dsc") for n in files) != 1 or len(files) < 2:
            raise ValueError("Incomplete signed Sources record")
        matches.append(files)
    if any(m != matches[0] for m in matches):
        raise ValueError("Conflicting signed source records for the same version")
    return matches[0] if matches else {}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_service_url(location, name):
    # The build service advertises HTTP download redirects. The same official
    # file service supports HTTPS. Never follow a cleartext or third-party URL.
    dest = urlsplit(location)
    if (dest.scheme not in ("http", "https") or dest.netloc != "files.build.openkylin.top" or dest.query or dest.fragment
            or not re.fullmatch(r"/[0-9]+/" + re.escape(name), dest.path)):
        raise ValueError("Unexpected build service redirect")
    return "https://files.build.openkylin.top" + dest.path


def source_url(data, name):
    if name not in data["source_files"]:
        raise ValueError("Unindexed source filename")
    prefix = "/openkylin/+archive/primary/+sourcefiles/"
    endpoint = prefix + "/".join(quote(part, safe="~.+-") for part in (data["source_package"], data["source_version"], name))
    connection = http.client.HTTPSConnection("build.openkylin.top", timeout=20, context=ssl.create_default_context(cafile="/vendor-ca.crt"))
    try:
        connection.request("HEAD", endpoint)
        response = connection.getresponse()
        if response.status == 200:
            return "https://build.openkylin.top" + endpoint
        if response.status not in (301, 302, 303, 307, 308):
            raise ValueError(f"Vendor source endpoint returned HTTP {response.status}")
        return file_service_url(response.getheader("Location", ""), name)
    finally:
        connection.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("op", choices=("select", "source", "source-url", "binary-location", "verify"))
    p.add_argument("record", type=Path)
    p.add_argument("args", nargs="*")
    cmd = p.parse_args()
    if cmd.op == "select":
        data = binary(*cmd.args)
    else:
        data = json.loads(cmd.record.read_text())
        if cmd.op == "binary-location":
            name, version = cmd.args
            print(*binary_location(apt("show", name + "=" + version), name, version, data["architecture"]), sep="\t")
            return
        if cmd.op == "source-url":
            print(source_url(data, cmd.args[0]))
            return
        if cmd.op == "source":
            query = subprocess.run(["apt-cache", "showsrc", "--only-source", data["source_package"]], capture_output=True, text=True)
            entries = source_files(query.stdout, data["source_package"], data["source_version"])
            data.update(source_files=entries, source_status="indexed" if entries else "exact source absent from signed Sources")
        else:
            mode, directory = cmd.args
            if mode not in {"inspect", "build"}:
                raise ValueError(f"Unknown source verification mode: {mode}")
            files = data["source_files"]
            if len(files) < 2 or sum(name.endswith(".dsc") for name in files) != 1:
                raise ValueError("Missing complete signed source file list")
            for name, expected in files.items():
                if mode == "inspect" and not name.endswith(".dsc"):
                    continue
                path = Path(directory) / name
                if path.is_symlink() or path.stat().st_size != expected["size"] or sha256(path) != expected["sha256"]:
                    raise ValueError(f"Source verification failed for {name}")
            data["source_status"] = "dsc-verified" if mode == "inspect" else "all-source-files-verified"
    cmd.record.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
