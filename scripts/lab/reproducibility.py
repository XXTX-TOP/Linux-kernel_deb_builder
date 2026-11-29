"""Compare both Debian container bytes and every named member on independent runners."""
import argparse
import hashlib
import json
import os
import subprocess
import tarfile
import time
from pathlib import Path


def digest(stream):
    sha = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        sha.update(chunk)
    return sha.hexdigest()


def manifest(root):
    info, = root.rglob("build-info.json")
    entries = {}
    for package in sorted(info.parent.glob("*.deb")):
        with package.open("rb") as f:
            entries[package.name] = digest(f)
        # A changed compression stream or ar header can alter a DEB even if
        # every extracted regular file is identical.
        members = subprocess.check_output(["ar", "t", str(package)], text=True).splitlines()
        entries[f"{package.name}/ar-list"] = subprocess.check_output(
            ["ar", "tv", str(package)], text=True, env=dict(os.environ, TZ="UTC", LC_ALL="C")).splitlines()
        for name in members:
            with subprocess.Popen(["ar", "p", str(package), name], stdout=subprocess.PIPE) as ar:
                entries[f"{package.name}/ar/{name}"] = digest(ar.stdout)
                if ar.wait():
                    raise ValueError(f"Could not read {name} from {package}")
        for option in ("--ctrl-tarfile", "--fsys-tarfile"):
            with subprocess.Popen(["dpkg-deb", option, str(package)], stdout=subprocess.PIPE) as proc:
                with tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
                    for index, obj in enumerate(tar):
                        path = f"{package.name}/{option}/{obj.name}"
                        if path in entries:
                            raise ValueError(f"Repeated member {path}")
                        entries[path] = [index, obj.type.hex(), obj.mode, obj.uid, obj.gid, obj.uname, obj.gname,
                                         obj.mtime, obj.linkname, obj.devmajor, obj.devminor, obj.pax_headers,
                                         digest(tar.extractfile(obj)) if obj.isfile() else None]
                # Read the archive padding before waiting for dpkg-deb.
                while proc.stdout.read(65536):
                    pass
                if proc.wait():
                    raise ValueError(f"Could not enumerate {package}")
    if not entries:
        raise ValueError("No Debian packages found")
    with (info.parent / "kernel.config").open("rb") as f:
        entries["kernel.config"] = digest(f)
    return entries


def compare(root, out):
    out.mkdir()
    start = time.monotonic()
    status = "PASS"
    difference_count = 0
    with (out / "differences.jsonl").open("w") as log:
        try:
            a, b = [json.loads((root / f"repro-{key}/manifest.json").read_text()) for key in ("a", "b")]
            if not a or not b:
                raise ValueError("Replica has no manifest entries")
            for key in sorted(a.keys() | b.keys()):
                if a.get(key) != b.get(key):
                    print(json.dumps({"path": key, "a": a.get(key), "b": b.get(key)}), file=log)
                    difference_count += 1
            status = "FAIL" if difference_count else "PASS"
            detail = f"{difference_count} differing paths among {len(a.keys() | b.keys())}. See differences.jsonl"
        except (OSError, ValueError) as exc:
            status, detail = "ERROR", str(exc)
    report = {"schema_version": 1, "suite": "reproducibility", "arch": os.environ["ARCH"],
              "version": os.environ["VERSION"], "profile": os.environ["PROFILE"], "compiler": "gcc",
              "baseline": None, "environment": {"toolchain": os.environ["IMAGE"], "revision": 1,
              "commit": os.environ["GITHUB_SHA"], "timestamp": "signed upstream Makefile mtime"},
              "tests": [{"name": "independent-debian-packages", "status": status, "detail": detail,
                         "seconds": round(time.monotonic() - start, 3)}]}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(status, detail)
    return status == "PASS"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("manifest", "compare"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "manifest":
        args.output.write_text(json.dumps(manifest(args.input), sort_keys=True) + "\n")
    else:
        raise SystemExit(0 if compare(args.input, args.output) else 1)
