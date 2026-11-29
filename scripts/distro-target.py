#!/usr/bin/env python3
"""Resolve allowlisted publisher images and their target release labels."""
import argparse
import json
from pathlib import Path
import re

TARGETS = json.loads((Path(__file__).resolve().parents[1]/"configs/distributions/targets.json").read_text())


def image(target, arch):
    row = TARGETS[target]
    ref = row["images"].get(arch)
    if not ref or not re.fullmatch(r"[a-z0-9_.-]+/[a-z0-9_.-]+@sha256:[a-f0-9]{64}", ref):
        raise ValueError(f"No pinned {arch} image for {target}")
    return ref


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    im = sub.add_parser("image")
    im.add_argument("id", choices=TARGETS)
    im.add_argument("arch", choices=("amd64", "arm64"))
    f = sub.add_parser("field")
    f.add_argument("id", choices=TARGETS)
    f.add_argument("key", choices=("os_id", "major", "target_release", "name"))
    sub.add_parser("list")
    args = parser.parse_args()
    try:
        if args.op == "list":
            print(json.dumps(TARGETS))
        elif args.op == "image":
            print(image(args.id, args.arch))
        else:
            print(TARGETS[args.id][args.key])
    except ValueError as error:
        parser.error(str(error))
