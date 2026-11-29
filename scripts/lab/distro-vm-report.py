"""Require the intended live userspace and running kernel before reporting a successful ISO test."""
import argparse
import json
import os
import re
from pathlib import Path


def tests(log, family, major, expected, completed):
    rows = []
    def add(name, status, detail):
        rows.append(dict(name=name, status=status, seconds=int(os.environ.get("SECONDS_USED", 0)) if name == "iso-live-boot" else 0,
                         detail=detail))
    identities = re.findall(r"^XXTX_LIVE ([a-z0-9-]+) ([^\s]+) ([^\s]+) ([^\s]+)$", log, re.M)
    ok = len(identities) == 1
    guest = identities[0] if ok else ("", "", "", "")
    ok = bool(ok and guest[0] == family and re.match(rf"^{re.escape(major)}(?:\.|$)", guest[1])
              and (expected is None or expected == guest[2]) and f"XXTX_LIVE_END {guest[2]}" in log.splitlines()
              and f"XXTX_UEFI_LIVE {guest[2]}" in log.splitlines() and completed)
    add("iso-live-boot", "PASS" if ok else "ERROR", " / ".join(guest) if ok else "Missing verified UEFI, userspace, kernel or completed guest probe. See serial.log and workflow logs.")
    desktop = re.search(r"^XXTX_DESKTOP (x11|wayland) user$", log, re.M)
    greeter = re.search(r"^XXTX_GREETER (x11|wayland)$", log, re.M)
    add("desktop-user-session", "PASS" if ok and desktop else "SKIP",
        desktop[1] if ok and desktop else "Only the graphical greeter was observed" if greeter else "No active graphical user session observed")
    for name in ("installed-system-boot", "immutable-update-and-snapshot-rollback", "physical-hardware"):
        add(name, "SKIP", "This run boots read-only official live media in an isolated virtual machine")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    root = a.directory
    root.mkdir(exist_ok=True)
    info_path = Path("bundle/build-info.json")
    info = json.loads(info_path.read_text()) if info_path.exists() else {}
    distro = os.environ["DISTRO"]
    media = next(line.split("\t") for line in Path(__file__).with_name("distro-media.tsv").read_text().splitlines()
                 if line.startswith(distro + "\t"))
    path = root / "boot.log"
    expected = None if os.environ["MODE"] == "vendor" else info.get("kernelrelease", "missing")
    rows = tests(path.read_text(errors="replace") if path.exists() else "", media[2], media[3], expected,
                 os.environ["OUTCOME"] == "success")
    report = dict(schema_version=1, suite="distro-vm", arch="amd64", version=info.get("version", media[1]),
                  profile=info.get("profile", "vendor"), compiler=info.get("compiler", "vendor"), baseline=media[1],
                  environment=dict(distro=distro, edition=media[1], boot="UEFI UKI Live", kernel=os.environ["MODE"],
                                   image_url=media[6], checksum_url=media[7], algorithm=media[4], checksum=media[5]),
                  tests=rows)
    (root / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(rows))
    raise SystemExit(0 if rows[0]["status"] == "PASS" else 1)
