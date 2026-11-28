#!/usr/bin/env python3
"""Install a matching kernel pair, or interactively purge an inactive pair."""
import argparse
import os
import platform
import re
import subprocess
from pathlib import Path


def field(path, name):
    return subprocess.check_output(["dpkg-deb", "-f", str(path), name], text=True).strip()


def apt_arguments(action, image, headers, running):
    if action == "install":
        paths = [Path(p).resolve(strict=True) for p in (image, headers)]
        names = [field(p, "Package") for p in paths]
        if field(paths[0], "Version") != field(paths[1], "Version"):
            raise ValueError("Image and header package versions differ")
        native = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
        if any(field(p, "Architecture") != native for p in paths):
            raise ValueError("Package architecture does not match this machine")
        targets = list(map(str, paths))
    elif action == "purge":
        names = targets = [image, headers]
    else:
        raise ValueError("Expected install or purge")
    match = re.fullmatch(r"linux-image-([0-9][a-z0-9.+~-]*)", names[0])
    if not match or names[1] != f"linux-headers-{match[1]}":
        raise ValueError("Expected an image and matching headers for one kernel release")
    if action == "purge" and match[1] == running:
        raise ValueError("Boot another kernel before removing the running kernel")
    return ["apt", action, "--", *targets]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "purge"])
    parser.add_argument("image")
    parser.add_argument("headers")
    args = parser.parse_args()
    try:
        command = apt_arguments(args.action, args.image, args.headers, platform.release())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"Invalid package pair: {exc}\n")
    return subprocess.call(([] if os.geteuid() == 0 else ["sudo", "--"]) + command)


if __name__ == "__main__":
    raise SystemExit(main())
