"""Verify the identity of three successive boots from a single persistent disk."""
import argparse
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("project")
    parser.add_argument("kind", choices=("nixos", "bootc"))
    options = parser.parse_args()
    for row in verify(options.log.read_text(errors="replace"), options.project, options.kind):
        print(" ".join(row))
