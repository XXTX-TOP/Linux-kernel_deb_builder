"""Separate native installed identities and deployment stages from installer and Live output."""
import argparse
import json
import re
from pathlib import Path


STAGES = (("base", "installed-system-boot"), ("updated", "atomic-update-boot"),
          ("rollback", "vendor-rollback-boot"))


def read_text(path):
    return path.read_text(errors="replace") if path.is_file() else ""


def observed_boot(data, stage, family, major):
    matches = re.findall(rf"^XXTX_INSTALLED {stage} {family} (\S+) (\S+)$", data, re.M)
    if len(matches) == 1 and matches[0][0].split(".")[0] == major:
        return matches[0]
    return "", ""


def phase_complete(lines, stage, family, project, vendor, kernel):
    done = f"XXTX_PHASE_DONE {stage} {family}" in lines
    if project:
        expected = project if stage == "updated" else vendor
        return (vendor != project and kernel == expected and done
                and f"XXTX_KERNEL_IDENTITY {stage} {kernel}" in lines)
    return stage == "base" or done or (stage == "updated" and "XXTX_UPDATED_MARKER_OK" in lines)


def row_result(previous, success, identity):
    if not previous:
        return "SKIP", "An earlier installed-system prerequisite did not pass"
    if success:
        return "PASS", identity
    return "ERROR", "Missing installed-system evidence; inspect installer-serial.log and per-stage boot diagnostics"


def report(distro, directory):
    family, major = {"deepin-25": ("deepin", "25"), "openkylin-2": ("openkylin", "2")}[distro]
    project = read_text(directory / "expected-project-release").strip()
    vendor = version = ""
    tests = []
    previous = True
    for stage, name in STAGES:
        data = read_text(directory / f"{stage}.log")
        distribution, kernel = observed_boot(data, stage, family, major)
        if stage == "base":
            vendor = kernel
        success = bool(kernel) and phase_complete(data.splitlines(), stage, family, project, vendor, kernel)
        status, detail = row_result(previous, success, f"{family} {distribution}, uname {kernel}, disk-only native loader")
        previous = status == "PASS"
        if previous:
            version = kernel
        elapsed = read_text(directory / f"{stage}-seconds.txt").strip()
        tests.append(dict(name=name, status=status, seconds=int(elapsed) if elapsed.isdecimal() else None, detail=detail))
    tests.append(dict(name="physical-hardware", status="SKIP", seconds=None, detail="This test uses a disposable QEMU machine"))
    return dict(schema_version=1, suite="installed-immutable", arch="amd64", version=project or version, profile=distro,
                compiler="project" if project else "vendor", baseline=None,
                environment="UEFI QEMU; offline publisher installation on an isolated persistent virtual disk", tests=tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("distro", choices=["deepin-25", "openkylin-2"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = report(args.distro, args.directory)
    (args.directory / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["tests"]))
