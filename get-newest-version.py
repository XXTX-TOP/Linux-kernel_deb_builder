#!/usr/bin/env python3
"""Resolve a kernel.org release and its matching source archive."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

RELEASES = "https://www.kernel.org/releases.json"
LEGACY_CHANNELS = {"0": "mainline", "1": "stable", "2": "longterm"}


def resolve(feed, channel):
    releases = [r for r in feed["releases"] if not r.get("iseol")]
    if channel == "stable":
        version = feed["latest_stable"]["version"]
        candidates = [r for r in releases if r["version"] == version]
    else:
        candidates = [r for r in releases if r["moniker"] == channel]
        if channel == "longterm":
            candidates.sort(key=lambda r: tuple(map(int, r["version"].split("."))), reverse=True)
    if not candidates:
        raise ValueError(f"No current {channel} release in {RELEASES}")
    version, source = candidates[0]["version"], candidates[0]["source"]
    if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?(?:-rc\d+)?", version):
        raise ValueError(f"Unexpected kernel version: {version!r}")
    url = urlsplit(source)
    if (url.scheme != "https" or url.hostname not in {"cdn.kernel.org", "www.kernel.org", "git.kernel.org"}
            or not url.path.endswith((f"/linux-{version}.tar.xz", f"/linux-{version}.tar.gz"))):
        raise ValueError(f"Unexpected source archive for Linux {version}: {source!r}")
    return version, source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", nargs="?", default="stable",
                        choices=["stable", "mainline", "longterm", *LEGACY_CHANNELS])
    parser.add_argument("--update-snapshots", type=Path, metavar="DIR",
                        help="refresh the three version/URL pairs used by the desktop tools")
    args = parser.parse_args()
    channel = LEGACY_CHANNELS.get(args.channel, args.channel)
    with urlopen(RELEASES, timeout=30) as response:
        feed = json.load(response)
    if args.update_snapshots:
        snapshots = {name: resolve(feed, name) for name in LEGACY_CHANNELS.values()}
        for name, (version, source) in snapshots.items():
            (args.update_snapshots / f"{name}.txt").write_text(version)
            (args.update_snapshots / f"{name}url.txt").write_text(source)
        return
    version, source = resolve(feed, channel)
    if args.channel in LEGACY_CHANNELS:
        # The original local installers use these two files.
        Path(f"/tmp/{channel}.txt").write_text(version)
        Path(f"/tmp/{channel}url.txt").write_text(source)
        print(f"Version:{version}\nUrl:{source}")
    else:
        print(version, source, sep="\t")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Could not resolve kernel release: {exc}")
