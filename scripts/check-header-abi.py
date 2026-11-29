#!/usr/bin/env python3
"""Check imported GNU libc symbol versions of all native ELF files in a headers deb."""

import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


OLDEST_LIBC = (2, 35)  # Ubuntu 22.04, the oldest supported release.


def incompatible_versions(version_info: str) -> list[str]:
    failures = []
    # Match the required version names, not the version definitions a file exports.
    in_needs = False
    for line in version_info.splitlines():
        if line.startswith("Version "):
            in_needs = line.startswith("Version needs section")
        if not in_needs:
            continue
        match = re.search(r"\bName: (GLIBC_[A-Za-z0-9_.]+)", line)
        if match:
            name = match[1]
            version = name.removeprefix("GLIBC_")
            if not re.fullmatch(r"\d+(?:\.\d+)+", version) or tuple(map(int, version.split("."))) > OLDEST_LIBC:
                failures.append(name)
    return sorted(set(failures))


def check(package: Path) -> None:
    found = set()
    problems = []
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary) / "host-tool"
        with subprocess.Popen(["dpkg-deb", "--fsys-tarfile", package], stdout=subprocess.PIPE) as unpack:
            assert unpack.stdout is not None
            with tarfile.open(fileobj=unpack.stdout, mode="r|") as members:
                for member in members:
                    if not member.isfile():
                        continue
                    stream = members.extractfile(member)
                    assert stream is not None
                    if stream.read(4) != b"\x7fELF":
                        continue
                    with target.open("wb") as output:
                        output.write(b"\x7fELF")
                        shutil.copyfileobj(stream, output)
                    result = subprocess.run(
                        ["readelf", "--version-info", "--wide", target], text=True,
                        capture_output=True, check=True, env={**os.environ, "LC_ALL": "C"},
                    )
                    found.add(member.name)
                    failures = incompatible_versions(result.stdout)
                    if failures:
                        problems.append(f"{member.name}: {', '.join(failures)}")
                    else:
                        print(f"Verified libc ABI: {member.name}")
            # dpkg-deb may still have trailing tar padding buffered in the pipe.
            with open(os.devnull, "wb") as sink:
                shutil.copyfileobj(unpack.stdout, sink)
            if unpack.wait():
                raise ValueError(f"Cannot unpack {package}")
    if not any(name.endswith("/scripts/mod/modpost") for name in found):
        raise ValueError("Missing ELF modpost in headers package")
    if problems:
        raise ValueError("Unsupported libc requirements (Ubuntu 22.04 baseline):\n" + "\n".join(problems))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(f"Usage: {sys.argv[0]} HEADERS.deb")
    try:
        check(Path(sys.argv[1]))
    except (ValueError, subprocess.SubprocessError, tarfile.TarError, OSError) as error:
        sys.exit(str(error))
