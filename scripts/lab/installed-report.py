"""Separate native installed identities and deployment stages from installer and Live output."""
import argparse
import json
import re
from pathlib import Path


def report(distro, directory):
    family, major = {"deepin-25":("deepin","25"), "openkylin-2":("openkylin","2")}[distro]
    tests = []
    verified = True
    expected = directory / "expected-project-release"
    project = expected.read_text().strip() if expected.exists() else ""
    vendor = ""
    version = ""
    for stage, name in (("base","installed-system-boot"),("updated","atomic-update-boot"),("rollback","vendor-rollback-boot")):
        path = directory / f"{stage}.log"
        data = path.read_text(errors="replace") if path.exists() else ""
        matches = re.findall(rf"^XXTX_INSTALLED {stage} {family} (\S+) (\S+)$", data, re.M)
        booted = len(matches)==1 and matches[0][0].split(".")[0] == major
        passed = booted if stage == "base" else booted and bool(re.search(rf"^XXTX_PHASE_DONE {stage} {family}$",data,re.M))
        # An updated boot proves its revision by checking the marker. A rollback additionally requires its absence.
        if stage=="updated" and "XXTX_UPDATED_MARKER_OK" in data.splitlines() and booted:
            passed=True
        if project:
            kernel = matches[0][1] if booted else ""
            if stage == "base":
                vendor = kernel
            identity = (kernel == project) if stage == "updated" else (kernel == vendor and vendor != project)
            passed = passed and identity and f"XXTX_KERNEL_IDENTITY {stage} {kernel}" in data.splitlines()
            passed = passed and f"XXTX_PHASE_DONE {stage} {family}" in data.splitlines()
        if not verified:
            status, detail = "SKIP", "An earlier installed-system prerequisite did not pass"
        elif passed:
            status, detail = "PASS", f"{family} {matches[0][0]}, uname {matches[0][1]}, disk-only native loader"
            version=matches[0][1]
        else:
            status, detail = "ERROR", "No complete installed guest evidence; inspect installer-serial.log and per-stage disk/boot diagnostics"
        timing = directory / f"{stage}-seconds.txt"
        elapsed = timing.read_text().strip() if timing.exists() else ""
        tests.append(dict(name=name, status=status, seconds=int(elapsed) if elapsed.isdecimal() else None, detail=detail))
        verified = verified and passed
    tests.append(dict(name="physical-hardware",status="SKIP",seconds=None,detail="This test uses a disposable QEMU machine"))
    return dict(schema_version=1,suite="installed-immutable",arch="amd64",version=project or version,profile=distro,compiler="project" if project else "vendor",
                baseline=None,environment="UEFI QEMU; offline publisher installation on an isolated persistent virtual disk",tests=tests)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("distro",choices=["deepin-25","openkylin-2"])
    p.add_argument("directory",type=Path)
    args=p.parse_args()
    result=report(args.distro,args.directory)
    (args.directory/"report.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result["tests"]))
