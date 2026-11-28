#!/usr/bin/env python3
"""Resolve a kernel.org release and its matching source archive."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RELEASES = "https://www.kernel.org/releases.json"
LEGACY_CHANNELS = {"0": "mainline", "1": "stable", "2": "longterm"}
COMPONENT = r"(?:0|[1-9][0-9]*)"
SERIES = rf"[1-9][0-9]*\.{COMPONENT}"
FINAL_VERSION = rf"{SERIES}(?:\.{COMPONENT})?"


def exact_release(version):
    """Return the canonical final-release archive and confirm its signature exists."""
    if not re.fullmatch(FINAL_VERSION, version):
        raise ValueError("Exact version must be a final release such as 6.12 or 6.12.30")
    parts = version.split(".")
    if len(parts) == 3 and parts[-1] == "0":
        version = ".".join(parts[:2])
    if int(parts[0]) < 3:
        raise ValueError("The vN.x kernel.org archive layout is supported from Linux 3 onward")
    base = f"https://cdn.kernel.org/pub/linux/kernel/v{parts[0]}.x/linux-{version}.tar"
    try:
        with urlopen(Request(f"{base}.sign", method="HEAD"), timeout=30):
            pass
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError(f"No signed kernel.org release for Linux {version}") from exc
        raise
    return version, f"{base}.xz"


def resolve(feed, channel, lts_series=None):
    if lts_series is not None and (channel != "longterm" or not re.fullmatch(SERIES, lts_series)):
        raise ValueError("An LTS series requires longterm and a major.minor value such as 6.12")
    releases = [r for r in feed["releases"] if not r.get("iseol")]
    if channel == "stable":
        version = feed["latest_stable"]["version"]
        candidates = [r for r in releases if r["version"] == version]
    else:
        candidates = [r for r in releases if r["moniker"] == channel]
        if channel == "longterm":
            if lts_series is not None:
                candidates = [r for r in candidates if ".".join(r["version"].split(".")[:2]) == lts_series]
            candidates.sort(key=lambda r: tuple(map(int, r["version"].split("."))), reverse=True)
    if not candidates:
        target = f"{channel} {lts_series}" if lts_series else channel
        raise ValueError(f"No current {target} release in {RELEASES}")
    version, source = candidates[0]["version"], candidates[0]["source"]
    pattern = rf"{FINAL_VERSION}(?:-rc[1-9][0-9]*)?" if channel == "mainline" else FINAL_VERSION
    if not re.fullmatch(pattern, version):
        raise ValueError(f"Unexpected kernel version: {version!r}")
    url = urlsplit(source)
    if (url.scheme != "https" or url.hostname not in {"cdn.kernel.org", "www.kernel.org", "git.kernel.org"}
            or not url.path.endswith((f"/linux-{version}.tar.xz", f"/linux-{version}.tar.gz"))):
        raise ValueError(f"Unexpected source archive for Linux {version}: {source!r}")
    return version, source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", nargs="?", default="stable",
                        choices=["stable", "mainline", "longterm", "exact", *LEGACY_CHANNELS])
    pins = parser.add_mutually_exclusive_group()
    pins.add_argument("--version", help="exact final-release version, for channel exact")
    pins.add_argument("--lts-series", help="maintained longterm series to follow, e.g. 6.12")
    parser.add_argument("--update-snapshots", type=Path, metavar="DIR",
                        help="refresh the three version/URL pairs used by the desktop tools")
    args = parser.parse_args()
    channel = LEGACY_CHANNELS.get(args.channel, args.channel)
    if args.update_snapshots and (args.version is not None or args.lts_series is not None or channel == "exact"):
        parser.error("snapshots describe the current channels and do not accept version pins")
    if (channel == "exact") != (args.version is not None):
        parser.error("channel exact and --version must be supplied together")
    if args.lts_series is not None and channel != "longterm":
        parser.error("--lts-series requires channel longterm")
    if channel == "exact":
        print(*exact_release(args.version), sep="\t")
        return
    with urlopen(RELEASES, timeout=30) as response:
        feed = json.load(response)
    if args.update_snapshots:
        snapshots = {name: resolve(feed, name) for name in LEGACY_CHANNELS.values()}
        for name, (version, source) in snapshots.items():
            (args.update_snapshots / f"{name}.txt").write_text(version)
            (args.update_snapshots / f"{name}url.txt").write_text(source)
        return
    version, source = resolve(feed, channel, args.lts_series)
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
