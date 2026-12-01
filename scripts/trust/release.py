"""Audit the public bytes of a signed release and generate a package-level inventory."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote
from urllib.request import Request, urlopen

FILENAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_~.+-]*")
TAG = re.compile(r"(?:kernel|formats|alpine|openwrt(?:-feed)?)-v[0-9][0-9a-z.+-]*-r[1-9][0-9]*")
PROJECT = Path(__file__).resolve().parents[2]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def signed_manifest(data):
    result = {}
    for line in data.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](\S+)", line)
        if not match or not FILENAME.fullmatch(match[2]) or match[2] in result:
            raise ValueError("Malformed, unsafe or repeated name in the signed release manifest")
        result[match[2]] = match[1]
    if not result:
        raise ValueError("Empty release manifest")
    return result


def public_json(url):
    with urlopen(
        Request(url, headers={"User-Agent": "xkernel-public-release-audit/1"}), timeout=45
    ) as response:
        return json.load(response)


def release_file(url, dest):
    # An isolated curl invocation never reads .curlrc, .netrc, or a GitHub token.
    subprocess.run(
        [
            "curl",
            "-q",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "3",
            "--connect-timeout",
            "20",
            "--output",
            dest,
            url,
        ],
        check=True,
    )


def index_assets(data, base):
    indexed = {}
    for asset in data["assets"]:
        name = asset["name"]
        if (
            not FILENAME.fullmatch(name)
            or name in indexed
            or asset["state"] != "uploaded"
            or asset["size"] < 1
            or unquote(asset["browser_download_url"]) != base + name
        ):
            raise ValueError("Unsafe, duplicated or unpublished release asset")
        indexed[name] = asset
    if not {"SHA256SUMS", "SHA256SUMS.sig"} <= indexed.keys():
        raise ValueError("Missing project-signed inventory")
    return indexed


def standalone_signatures(indexed, signed):
    standalone = {"SHA256SUMS", "SHA256SUMS.sig"}
    for name in ("upgrade.json", "feed.json"):
        if name in signed and name + ".sig" in indexed:
            standalone.add(name + ".sig")
    if indexed.keys() != signed.keys() | standalone:
        raise ValueError("Published assets and signed manifest disagree")
    return standalone


def verify_manifest_signature(root, ring):
    signature = subprocess.check_output(
        ["gpgv", "--status-fd=1", "--keyring", ring, root / "SHA256SUMS.sig", root / "SHA256SUMS"], text=True
    )
    signers = [line.split()[2] for line in signature.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
    if len(signers) != 1:
        raise ValueError("Expected exactly one project manifest signature")
    return signers


def verified_release(repo, tag, root, catalog=None):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo) or not TAG.fullmatch(tag):
        raise ValueError("Expected a signed project release tag")
    api = f"https://api.github.com/repos/{repo}"
    data = json.loads(catalog.read_text()) if catalog else public_json(f"{api}/releases/tags/{tag}")
    if data["draft"] or data["tag_name"] != tag or not data["published_at"]:
        raise ValueError("Expected a public published release")
    base = f"https://github.com/{repo}/releases/download/{tag}/"
    indexed = index_assets(data, base)
    def get(name):
        dest = root / name
        release_file(indexed[name]["browser_download_url"], dest)
        digest = sha(dest)
        if dest.stat().st_size != indexed[name]["size"] or indexed[name]["digest"] != "sha256:" + digest:
            raise ValueError(f"Public release size or GitHub digest mismatch: {name}")
        return name, digest

    root.mkdir(parents=True)
    ring = root.parent / "project-release.gpg"
    subprocess.run(
        ["gpg", "--batch", "--dearmor", "--output", ring, PROJECT / "keys/release.asc"], check=True
    )
    for name in ("SHA256SUMS", "SHA256SUMS.sig"):
        get(name)
    signers = verify_manifest_signature(root, ring)
    signed = signed_manifest((root / "SHA256SUMS").read_text())
    standalone = standalone_signatures(indexed, signed)
    with ThreadPoolExecutor(max_workers=3) as executor:
        hashed = dict(executor.map(get, sorted(indexed.keys() - {"SHA256SUMS", "SHA256SUMS.sig"})))
    for name, expected in signed.items():
        if hashed[name] != expected:
            raise ValueError(f"Signed checksum mismatch: {name}")
    for name in sorted(standalone - {"SHA256SUMS", "SHA256SUMS.sig"}):
        subprocess.run(["gpgv", "--keyring", ring, root / name, root / name.removesuffix(".sig")], check=True)
    if "InRelease" in signed:
        subprocess.run(["gpgv", "--keyring", ring, root / "InRelease"], check=True)
        subprocess.run(["gpgv", "--keyring", ring, root / "Release.gpg", root / "Release"], check=True)
    return data, signed, signers, base


def native_signatures(root, signed):
    """Independently verify public RPM and Pacman signatures in a project-only keyring."""
    records = []
    rpms = sorted(name for name in signed if name.endswith(".rpm"))
    if rpms:
        database = root.parent / "rpmdb"
        database.mkdir()
        subprocess.run(["rpm", "--dbpath", database, "--import", PROJECT / "keys/release.asc"], check=True)
        for name in rpms:
            result = subprocess.check_output(["rpmkeys", "--dbpath", database, "-Kv", root / name], text=True)
            if not re.search(r"Signature.*: OK$", result, re.MULTILINE):
                raise ValueError(f"Missing valid embedded RPM signature: {name}")
            records.append({"file": name, "format": "RPM embedded OpenPGP"})
    for name in sorted(n for n in signed if n.endswith(".pkg.tar.zst")):
        signature = name + ".sig"
        if signature not in signed:
            raise ValueError(f"Missing signed Pacman package signature: {name}")
        subprocess.run(
            ["gpgv", "--keyring", root.parent / "project-release.gpg", root / signature, root / name],
            check=True,
        )
        records.append({"file": name, "format": "Pacman detached OpenPGP"})
    return records


def feed_package(file, feed, feed_files):
    if file not in feed_files:
        raise ValueError(f"Signed feed package is absent from the SDK manifest: {file}")
    match = (
        re.fullmatch(r"([^_]+)_([0-9][^_]+)_([A-Za-z0-9_]+)\.ipk", file)
        if file.endswith(".ipk")
        else re.fullmatch(r"(.+?)-([0-9][A-Za-z0-9.+~_-]*-r[0-9]+)\.apk", file)
    )
    if not match:
        raise ValueError(f"Unrecognized package archive: {file}")
    name, version = match[1], match[2]
    arch = match[3] if file.endswith(".ipk") else feed["target"]
    fmt = feed["format"]
    return name, version, arch, fmt


def kernel_archive(file):
    match = re.fullmatch(r"linux-(.+)-r([0-9]+)-(amd64|arm64)\.tar\.zst", file)
    if not match:
        raise ValueError(f"Unrecognized kernel archive {file}")
    name, version, arch, fmt = file, match[1] + "-r" + match[2], match[3], "kernel archive"
    return name, version, arch, fmt


def firmware_package(file, obj, digest, firmware, record):
    if record["sha256"] != digest or record["bytes"] != obj.stat().st_size:
        raise ValueError(f"Firmware manifest disagrees with the signed asset: {file}")
    return file, firmware["version"], firmware["target"], "firmware"


def alpine_packages(root, signed, tag):
    image = "alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2"
    key = "xxtx-alpine.rsa.pub"
    if key not in signed or (root / key).read_bytes() != (PROJECT / "keys" / key).read_bytes():
        raise ValueError("Alpine public key differs from the pinned project key")
    entries = {}
    for arch in ("x86_64", "aarch64"):
        index = f"Packages-{arch}.adb"
        if index not in signed:
            raise ValueError(f"Missing Alpine package index: {index}")
        rows = json.loads(subprocess.check_output([
            "docker", "run", "--rm", "--network=none", "--read-only",
            "-v", f"{PROJECT / 'keys' / key}:/keys/{key}:ro",
            "-v", f"{root.resolve()}:/assets:ro", "-v", f"{PROJECT / 'scripts/alpine/audit.sh'}:/audit.sh:ro",
            image, "sh", "/audit.sh", arch,
        ], text=True))
        version = tag.removeprefix("alpine-v").rsplit("-r", 1)[0]
        kernel = "linux-xxtx-" + version.replace(".", "-") + "-generic"
        if {r["name"] for r in rows} != {kernel, kernel + "-dev", "linux-xxtxtop"} or len(rows) != 3:
            raise ValueError(f"Expected image, development and metapackage for {arch}")
        for row in rows:
            name, version = row["name"], row["version"]
            filename = f"{name}-{version}-{arch}.apk"
            if row["arch"] != arch or filename not in signed or filename in entries:
                raise ValueError("Alpine native index and signed release assets disagree")
            entries[filename] = dict(file=filename, name=name, version=version, arch=arch,
                                     format="apk", sha256=signed[filename])
    if entries.keys() != {n for n in signed if n.endswith(".apk")}:
        raise ValueError("Alpine release contains an unindexed package")
    return sorted(entries.values(), key=lambda row: row["file"])


def inventory(root, signed, tag):
    if tag.startswith("alpine-v"):
        return alpine_packages(root, signed, tag)
    entries = []
    family = tag.partition("-v")[0]
    firmware = json.loads((root / "firmware.json").read_text()) if (root / "firmware.json").exists() else {}
    firmware_files = {r["name"]: r for r in firmware.get("files", [])}
    feed = json.loads((root / "feed.json").read_text()) if family == "openwrt-feed" else {}
    feed_files = {r["name"] for r in feed.get("input_packages", [])}
    for file, digest in sorted(signed.items()):
        obj = root / file
        if file.endswith(".deb"):
            name, version, arch = [
                subprocess.check_output(["dpkg-deb", "-f", obj, field], text=True).strip()
                for field in ("Package", "Version", "Architecture")
            ]
            fmt = "deb"
        elif file.endswith(".rpm"):
            name, version, arch = subprocess.check_output(
                ["rpm", "-qp", "--qf", "%{NAME}\t%{VERSION}-%{RELEASE}\t%{ARCH}", obj], text=True
            ).split("\t")
            fmt = "rpm"
        elif file.endswith(".pkg.tar.zst"):
            text = subprocess.check_output(["bsdtar", "-xOf", obj, ".PKGINFO"], text=True)
            fields = dict(line.split(" = ", 1) for line in text.splitlines() if " = " in line)
            name, version, arch = (fields[k] for k in ("pkgname", "pkgver", "arch"))
            fmt = "alpm"
        elif file in firmware_files:
            name, version, arch, fmt = firmware_package(file, obj, digest, firmware, firmware_files[file])
        elif file.endswith(".tar.zst") and family == "formats":
            name, version, arch, fmt = kernel_archive(file)
        elif file.endswith((".apk", ".ipk")) and family == "openwrt-feed":
            name, version, arch, fmt = feed_package(file, feed, feed_files)
        else:
            continue
        entries.append(dict(file=file, sha256=digest, name=name, version=version, arch=arch, format=fmt))
    if not entries:
        raise ValueError("No supported installable release subjects")
    return entries


def bom_records(entries, root, base):
    records = [
        dict(
            name=r["name"],
            version=r["version"],
            kind="firmware" if r["format"] == "firmware" else "library",
            file=r["file"],
            digest=r["sha256"],
            url=base + quote(r["file"]),
            detail=f"{r['format']} / {r['arch']}",
        )
        for r in entries
    ]
    source = root / "resolved-packages.txt"
    if source.exists():
        for line in source.read_text().splitlines():
            if not line.strip():
                continue
            row = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_+.-]*) - (\S+)", line)
            if not row:
                raise ValueError(f"Unrecognized firmware package record: {line}")
            records.append(
                dict(
                    name=row[1],
                    version=row[2],
                    kind="library",
                    detail="OpenWrt resolved firmware package manifest",
                )
            )
    return records


def bills(tag, release, records):
    date = release["published_at"]
    url = release["html_url"]
    sp = dict(
        spdxVersion="SPDX-2.3",
        dataLicense="CC0-1.0",
        SPDXID="SPDXRef-DOCUMENT",
        name=tag,
        documentNamespace=f"{url}/sbom/{uuid.uuid5(uuid.NAMESPACE_URL, url)}/spdx",
        creationInfo={"created": date, "creators": ["Tool: XKTRUST-1"]},
        packages=[],
        relationships=[],
    )
    cd = dict(
        bomFormat="CycloneDX",
        specVersion="1.6",
        version=1,
        serialNumber="urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, url)),
        metadata={
            "timestamp": date,
            "component": {"type": "application", "name": tag, "bom-ref": "release", "version": tag},
        },
        components=[],
        dependencies=[],
    )
    for index, row in enumerate(records):
        ref = "component-" + str(index + 1)
        sid = "SPDXRef-" + ref
        pkg = dict(
            SPDXID=sid,
            name=row["name"],
            versionInfo=row["version"],
            downloadLocation=row.get("url", "NOASSERTION"),
            filesAnalyzed=False,
            licenseConcluded="NOASSERTION",
            licenseDeclared="NOASSERTION",
            copyrightText="NOASSERTION",
            summary=row["detail"],
        )
        component = {
            "bom-ref": ref,
            "type": row["kind"],
            "name": row["name"],
            "version": row["version"],
            "description": row["detail"],
        }
        if "digest" in row:
            pkg["checksums"] = [dict(algorithm="SHA256", checksumValue=row["digest"])]
            component["hashes"] = [dict(alg="SHA-256", content=row["digest"])]
            component["externalReferences"] = [dict(type="distribution", url=row["url"])]
        sp["packages"].append(pkg)
        sp["relationships"].append(
            dict(spdxElementId="SPDXRef-DOCUMENT", relationshipType="DESCRIBES", relatedSpdxElement=sid)
        )
        cd["components"].append(component)
    cd["dependencies"].append({"ref": "release", "dependsOn": [c["bom-ref"] for c in cd["components"]]})
    return sp, cd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("tag")
    parser.add_argument("out", type=Path)
    parser.add_argument("--catalog", type=Path, help="Official release API response fetched separately")
    args = parser.parse_args()
    out = args.out.resolve()
    release, signed, signers, base = verified_release(args.repository, args.tag, out / "assets", args.catalog)
    entries = inventory(out / "assets", signed, args.tag)
    records = bom_records(entries, out / "assets", base)
    sp, cd = bills(args.tag, release, records)
    products = out / "reports"
    products.mkdir()
    report = dict(
        schema_version=1,
        release=release["html_url"],
        tag=args.tag,
        anonymous=True,
        catalog_source="separate GitHub API lookup" if args.catalog else "anonymous GitHub API",
        github_release_immutable=release.get("immutable"),
        github_assets=len(release["assets"]),
        signed_assets=len(signed),
        signers=signers,
        native_signatures=([dict(file=n, format="Alpine APK signature") for n in sorted(signed)
                            if n.endswith((".apk", ".adb"))] if args.tag.startswith("alpine-v")
                           else native_signatures(out / "assets", signed)),
        subjects=entries,
        manifest_sha256=sha(out / "assets/SHA256SUMS"),
        inventory_components=len(records),
    )
    for name, value in [("release-audit.json", report), ("release.spdx.json", sp), ("release.cdx.json", cd)]:
        (products / name).write_text(json.dumps(value, indent=2) + "\n")
    # Include the release manifest in both attestations for a compact public verification target.
    with (products / "subjects.SHA256").open("w") as sums:
        sums.write(report["manifest_sha256"] + "  SHA256SUMS\n")
        for entry in entries:
            sums.write(entry["sha256"] + "  " + entry["file"] + "\n")
    # A separate provenance statement binds each public, signed test record to this re-verification.
    tests = {
        name: value
        for name, value in signed.items()
        if re.fullmatch(
            r"(?:boot|compatibility)-[A-Za-z0-9_-]+\.log|(?:network-report|upgrade-test)\.json", name
        )
    }
    if tests:
        (products / "test-evidence.SHA256").write_text(
            "".join(f"{value}  {name}\n" for name, value in sorted(tests.items()))
        )
    shutil.copyfile(out / "assets/SHA256SUMS", products / "release.SHA256SUMS")


if __name__ == "__main__":
    main()
