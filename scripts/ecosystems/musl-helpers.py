"""Replace every native executable or shared host tool in an authenticated header package."""
import argparse
import shutil
import subprocess
from pathlib import Path


def kind(path):
    if path.is_symlink() or not path.is_file():
        return 0
    with path.open("rb") as stream:
        head = stream.read(20)
    if len(head) != 20 or head[:4] != b"\x7fELF":
        return 0
    return int.from_bytes(head[16:18], "little" if head[5] == 1 else "big")


def replace(headers, build):
    count = 0
    for target in sorted(headers.rglob("*")):
        if kind(target) not in (2, 3):
            continue
        relative = target.relative_to(headers)
        source = build / relative
        if kind(source) not in (2, 3):
            raise ValueError(f"Missing native Alpine host tool for {relative}")
        program = subprocess.check_output(["readelf", "-lW", source], text=True)
        dynamic = subprocess.check_output(["readelf", "-dW", source], text=True)
        if "ld-musl-" not in program or "libc.so.6" in dynamic:
            raise ValueError(f"Host program lacks a native musl interpreter: {relative}")
        shutil.copyfile(source, target)
        count += 1
        print(relative)
    if not count:
        raise ValueError("Header package contains no native host executables")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("headers", type=Path)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    replace(args.headers, args.build)
