"""Kernel.org version, source transport and release-signing policy."""

import argparse
import re
from enum import Enum
from pathlib import Path
from typing import NamedTuple, Optional, TypedDict

RELEASES = "https://www.kernel.org/releases.json"
NUMBER = r"(?:0|[1-9][0-9]*)"
SERIES = rf"[1-9][0-9]*\.{NUMBER}"
VERSION = re.compile(rf"({SERIES})(?:\.({NUMBER}))?(?:-rc([1-9][0-9]*))?")
LINUS = "ABAF11C65A2970B130ABE3C479BE3E4300411886"
MAINTAINERS = frozenset({LINUS, "647F28654894E3BD457199BE38DBBDC86092693E",
                         "E27E5D8A3403A2EF66873BBCDEA66FF797772CDC"})


class SourceKind(str, Enum):
    TARBALL = "tarball"
    GIT_TAG = "git-tag"


class KernelVersion(NamedTuple):
    series: str
    patch: Optional[int]
    rc: Optional[int]

    @classmethod
    def parse(cls, value: str) -> "KernelVersion":
        match = VERSION.fullmatch(value) if isinstance(value, str) else None
        if not match or (match[2] is not None and match[3] is not None):
            raise ValueError(f"Unexpected kernel version: {value!r}")
        return cls(match[1], int(match[2]) if match[2] is not None else None,
                   int(match[3]) if match[3] is not None else None)

    @property
    def final(self) -> str:
        return self.series if not self.patch else f"{self.series}.{self.patch}"

    @property
    def ordering(self) -> tuple[int, int, int]:
        major, minor = self.series.split(".")
        return int(major), int(minor), self.patch or 0

    def tarball_url(self) -> str:
        if self.rc or self.ordering[0] < 3:
            raise ValueError("Signed vN.x tarballs require a final release from Linux 3 onward")
        return f"https://cdn.kernel.org/pub/linux/kernel/v{self.ordering[0]}.x/linux-{self.final}.tar.xz"


class KernelRelease(NamedTuple):
    # Preserve the public (version, source) tuple interface.
    version: str
    source: str

    def source_kind(self) -> SourceKind:
        parsed = KernelVersion.parse(self.version)
        if parsed.rc is None and self.source == parsed.tarball_url() and self.version == parsed.final:
            return SourceKind.TARBALL
        if parsed.patch is None and self.source == f"https://git.kernel.org/torvalds/t/linux-{self.version}.tar.gz":
            return SourceKind.GIT_TAG
        raise ValueError(f"Unexpected source archive for Linux {self.version}: {self.source!r}")


class FeedEntry(TypedDict):
    moniker: str
    version: str
    iseol: bool
    source: Optional[str]  # linux-next has no archive


class StableVersion(TypedDict):
    version: str


class ReleaseFeed(TypedDict):
    latest_stable: StableVersion
    releases: list[FeedEntry]


def resolve(feed: ReleaseFeed, channel: str, lts_series: Optional[str] = None) -> KernelRelease:
    if channel not in {"stable", "longterm", "mainline"}:
        raise ValueError(f"Unknown release channel {channel!r}")
    if lts_series is not None and (channel != "longterm" or not re.fullmatch(SERIES, lts_series)):
        raise ValueError("An LTS series requires longterm and a major.minor value such as 6.12")
    releases = [r for r in feed["releases"] if not r.get("iseol")]
    if channel == "stable":
        candidates = [r for r in releases if r["version"] == feed["latest_stable"]["version"]
                      and r["moniker"] in {"mainline", "stable", "longterm"}]
    else:
        candidates = [r for r in releases if r["moniker"] == channel]
    if channel == "longterm":
        if lts_series is not None:
            candidates = [r for r in candidates if KernelVersion.parse(r["version"]).series == lts_series]
        candidates.sort(key=lambda r: KernelVersion.parse(r["version"]).ordering, reverse=True)
    if not candidates:
        target = f"{channel} {lts_series}" if lts_series else channel
        raise ValueError(f"No current {target} release in {RELEASES}")
    version, source = candidates[0]["version"], candidates[0]["source"]
    parsed = KernelVersion.parse(version)
    if channel != "mainline" and parsed.rc is not None:
        raise ValueError(f"Unexpected kernel version for {channel}: {version!r}")
    if not isinstance(source, str):
        raise ValueError(f"Missing official source for Linux {version}")
    release = KernelRelease(version, source)
    release.source_kind()
    return release


def verified_signer(status: str, kind: SourceKind) -> str:
    """Require a single valid, currently acceptable signature from a pinned primary key."""
    rejected = {"EXPKEYSIG", "REVKEYSIG", "EXPSIG", "BADSIG", "ERRSIG", "NO_PUBKEY",
                "NODATA", "FAILURE", "BADARMOR", "KEYREVOKED", "KEYEXPIRED", "SIGEXPIRED"}
    signers = []
    for line in status.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[0] != "[GNUPG:]":
            continue
        if parts[1] in rejected:
            raise ValueError(f"Rejected upstream signature: {parts[1]}")
        if parts[1] == "VALIDSIG":
            # GnuPG emits the signing-key fingerprint plus an optional primary
            # fingerprint when signing via a subkey. A missing primary is only
            # acceptable when the signing key itself is pinned.
            if len(parts) not in (11, 12) or not re.fullmatch(r"[A-F0-9]{40}", parts[2]):
                raise ValueError("Malformed GnuPG VALIDSIG status")
            signers.append(parts[11] if len(parts) == 12 else parts[2])
    allowed = {LINUS} if kind == SourceKind.GIT_TAG else MAINTAINERS
    if len(signers) != 1 or signers[0] not in allowed:
        raise ValueError("Expected exactly one signature from an approved kernel.org release key")
    return signers[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    source = commands.add_parser("source-kind")
    source.add_argument("version")
    source.add_argument("source")
    signer = commands.add_parser("verified-signer")
    signer.add_argument("kind", choices=[kind.value for kind in SourceKind])
    signer.add_argument("status", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "source-kind":
            print(KernelRelease(args.version, args.source).source_kind().value)
        else:
            print(verified_signer(args.status.read_text(errors="replace"), SourceKind(args.kind)))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
