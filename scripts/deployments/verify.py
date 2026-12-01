"""Verify the identity of three successive boots from a single persistent disk."""
import argparse
import json
import re
from pathlib import Path


def verify(log, project, kind):
    identity = {"nixos": r"/nix/store/[a-z0-9]{32}-[^\s]+", "bootc": r"sha256:[a-f0-9]{64}"}[kind]
    rows = re.findall(rf"^XXTX_DEPLOY (base|updated|rollback) (\S+) ({identity})$", log, re.M)
    if [row[0] for row in rows] != ["base", "updated", "rollback"]:
        raise ValueError("Missing, repeated or out-of-order boot receipts")
    base, updated, rollback = rows
    if base[1:] != rollback[1:] or updated[1] != project or base[1] == project or base[2] == updated[2]:
        raise ValueError("Observed kernel release or deployment identity differs from the expected transition")
    return rows


def report(rows, project, kind, elapsed):
    tests = [dict(name=stage + "-boot", status="PASS", seconds=None, detail=f"{release} {identity}")
             for stage, release, identity in rows]
    tests.append(dict(name="install-switch-and-rollback", status="PASS" if rows else "ERROR", seconds=elapsed,
                      detail="See the three disk boot receipts in boot.log"))
    return dict(schema_version=1, suite="installed-deployment", arch="amd64", profile=kind, version=project,
                baseline=None, environment="Persistent QEMU UEFI disk", tests=tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("project")
    parser.add_argument("kind", choices=("nixos", "bootc"))
    parser.add_argument("--report", type=Path)
    parser.add_argument("--seconds", type=int)
    options = parser.parse_args()
    rows = []
    try:
        rows = verify(options.log.read_text(errors="replace"), options.project, options.kind)
    finally:
        if options.report:
            options.report.write_text(json.dumps(report(rows, options.project, options.kind, options.seconds), indent=2) + "\n")
    for row in rows:
        print(" ".join(row))
