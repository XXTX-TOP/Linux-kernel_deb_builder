#!/usr/bin/env python3
"""Resolve public fixed and rolling APT endpoints from the repository's Releases."""
import argparse
import json
import re
import subprocess
import time


TAG = re.compile(r"kernel-v[0-9]+\.[0-9]+(?:\.[0-9]+)?-r[1-9][0-9]*")


def public_release(repository, path):
    endpoint = f"repos/{repository}/releases/{path}"
    for attempt in range(3):
        result = subprocess.run(["gh", "api", "--include", endpoint], capture_output=True, timeout=45)
        headers, _, body = result.stdout.replace(b"\r\n", b"\n").partition(b"\n\n")
        fields = headers.splitlines()
        status = fields[0].split() if fields else []
        limits = {k.lower(): v.strip() for line in fields[1:] if b":" in line for k, v in [line.split(b":", 1)]}
        limited = (status[1:2] == [b"429"] or
                   (status[1:2] == [b"403"] and (b"rate limit" in body.lower() or b"retry-after" in limits
                                                  or limits.get(b"x-ratelimit-remaining") == b"0")))
        if not limited or attempt == 2:
            break
        delay = 60 * (2 ** attempt)
        retry = limits.get(b"retry-after", b"")
        reset = limits.get(b"x-ratelimit-reset", b"")
        if retry.isdigit():
            delay = max(1, int(retry))
        elif limits.get(b"x-ratelimit-remaining") == b"0" and reset.isdigit():
            delay = max(1, int(reset) - int(time.time()) + 1)
        if delay > 120:
            raise RuntimeError(f"GitHub rate limit: retry after {delay}s")
        time.sleep(delay)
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
