#!/usr/bin/env python3
"""Resolve public fixed and rolling APT endpoints from the repository's Releases."""
import argparse
import json
import re
import subprocess


TAG = re.compile(r"kernel-v[0-9]+\.[0-9]+(?:\.[0-9]+)?-r[1-9][0-9]*")


def public_release(repository, path):
    endpoint = f"repos/{repository}/releases/{path}"
    result = subprocess.run(["gh", "api", "--include", endpoint], capture_output=True, timeout=45)
    headers, _, body = result.stdout.replace(b"\r\n", b"\n").partition(b"\n\n")
    status = headers.splitlines()[0].split() if headers else []
    if status[1:2] == [b"404"]:
        return None
    result.check_returncode()
    data = json.loads(body)
    tag = data["tag_name"]
    if (data["draft"] or data["prerelease"] or not data.get("published_at") or not TAG.fullmatch(tag)
            or data["html_url"] != f"https://github.com/{repository}/releases/tag/{tag}"):
        raise ValueError("The public release is not a project kernel release")
    return tag


def resolve(repository, requested, lookup=public_release):
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Invalid GitHub repository")
    if requested and not TAG.fullmatch(requested):
        raise ValueError("Expected a fixed kernel-vVERSION-rREVISION release tag")
    latest = lookup(repository, "latest")
    if requested:
        if lookup(repository, f"tags/{requested}") != requested:
            raise ValueError(f"The requested tag has no public release: {requested}")
        if not latest:
            raise ValueError("The public rolling release is unavailable")
    return requested or latest or "", latest or ""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("tag", nargs="?", default="")
    args = parser.parse_args()
    fixed, rolling = resolve(args.repository, args.tag)
    print(f"fixed={fixed}\nrolling={rolling}")
