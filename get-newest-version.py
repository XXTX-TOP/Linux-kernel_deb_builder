#!/usr/bin/env python3
"""Resolve a kernel.org release and its matching source archive."""

import argparse
import json
import os
import sys
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.kernel_builder.upstream import RELEASES, KernelRelease, KernelVersion, ReleaseFeed, resolve

LEGACY_CHANNELS = {"0": "mainline", "1": "stable", "2": "longterm"}


def exact_release(version: str) -> KernelRelease:
    """Confirm an official .tar.sign exists for the requested final version."""
    parsed = KernelVersion.parse(version)
    release = KernelRelease(parsed.final, parsed.tarball_url())
    signature = release.source.removesuffix(".xz") + ".sign"
    try:
        with urlopen(Request(signature, method="HEAD"), timeout=30):
            pass
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError(f"No signed kernel.org release for Linux {parsed.final}") from exc
        raise
    return release


def write_snapshot(path: Path, value: str) -> None:
    # Replacing the destination leaves any pre-existing symlink target untouched.
    with NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as temp:
        temporary = Path(temp.name)
        try:
            temp.write(value)
            temp.flush()
            os.chmod(temp.name, 0o644)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", nargs="?", default="stable",
                        choices=["stable", "mainline", "longterm", "exact", *LEGACY_CHANNELS])
    pins = parser.add_mutually_exclusive_group()
    pins.add_argument("--version", help="exact final-release version, for channel exact")
    pins.add_argument("--lts-series", help="maintained longterm series to follow, e.g. 6.12")
    parser.add_argument("--update-snapshots", type=Path, metavar="DIR",
                        help="refresh the three version/URL pairs in this directory")
    parser.add_argument("--format", choices=("tsv", "json"), help="stdout format (default: tab-separated)")
    args = parser.parse_args()
    channel = LEGACY_CHANNELS.get(args.channel, args.channel)
    if args.update_snapshots and (args.version is not None or args.lts_series is not None or channel == "exact"):
        parser.error("snapshots describe the current channels and do not accept version pins")
    if (channel == "exact") != (args.version is not None):
        parser.error("channel exact and --version must be supplied together")
    if args.lts_series is not None and channel != "longterm":
        parser.error("--lts-series requires channel longterm")
    if channel == "exact":
        release = exact_release(args.version)
    else:
        with urlopen(RELEASES, timeout=30) as response:
            feed: ReleaseFeed = json.load(response)
        if args.update_snapshots:
            snapshots = {name: resolve(feed, name) for name in LEGACY_CHANNELS.values()}
            for name, result in snapshots.items():
                write_snapshot(args.update_snapshots / f"{name}.txt", result.version)
                write_snapshot(args.update_snapshots / f"{name}url.txt", result.source)
            return
        release = resolve(feed, channel, args.lts_series)
    if args.format == "json":
        print(json.dumps(release._asdict()))
    elif args.channel in LEGACY_CHANNELS and args.format is None:
        print(f"Version:{release.version}\nUrl:{release.source}")
    else:
        print(*release, sep="\t")


if __name__ == "__main__":
    try:
        main()
    except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"[E2001] Could not resolve kernel release: {exc}")
