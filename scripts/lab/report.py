#!/usr/bin/env python3
"""Validate the guest serial protocol and emit a v1 lab report, including incomplete runs."""
import argparse
import json
import os
import sys
from pathlib import Path

GUEST = ["kselftest.timers.nanosleep", "storage.tmpfs", "cpu.smp"]
DEEP = ["network.ipv4", "network.ipv6", "scheduler.cgroup2", "storage.ext4", "ltp.getpid01",
        "scheduler.affinity", "security.seccomp", "security.aslr", "network.namespace", "iperf3.udp",
        "stress-ng", "sysbench", "memtester", "hackbench", "cyclictest", "fio.tmpfs", "iperf3.loopback"]
DISTROS = Path(__file__).with_name("distributions.txt").read_text().splitlines()
# These workloads require a distinct guest, installation medium, devices or instrumented kernel.
DEFERRED = {
    "UnixBench": "UnixBench workload is not present in this initramfs",
    "lmbench": "lmbench workload is not present in this initramfs",
    "Netperf": "no dedicated benchmark peer is attached",
    "perf bench": "no target-matched perf executable in this initramfs",
    "STREAM": "STREAM implementation is not staged",
    "CoreMark": "CoreMark sources are not staged",
    "systemd-analyze": "initramfs uses a dedicated PID 1, without systemd",
    "Phoronix Test Suite": "no Phoronix suite or workload staged",
    "will-it-scale": "workload is not staged",
    "schbench": "workload is not staged",
    "KVM": "guest is booted with TCG and no nested KVM device",
    "GRUB rollback": "trial-boot evidence requires a persistent installed OS",
}
for reason, names in {
    "requires a separately instrumented kernel": ["KASAN", "UBSAN", "KCSAN", "lockdep", "GCOV", "KCOV"],
    "source-analysis tool outside this binary workload": ["Sparse", "Smatch"],
    "guest network fixture not staged": ["BBR", "WireGuard", "eBPF", "XDP", "NFTables", "VLAN"],
    "corresponding disk image or assembly is not staged": ["Btrfs", "XFS", "NTFS3", "LVM", "RAID"],
    "dedicated memory workload not staged": ["ZRAM", "ZSWAP", "MGLRU", "OOM", "HugePages"],
    "requires runtime and root filesystem fixtures": ["Docker", "OverlayFS"],
    "policy and enforcement fixtures not staged": ["AppArmor", "SELinux", "module signing"],
    "direct kernel boot does not load firmware or a bootloader": ["UEFI", "GRUB"],
    "requires a multi-boot guest": ["reboot"],
    "dedicated scheduler measurement not staged": ["CPU hotplug", "preemption"],
}.items():
    DEFERRED.update(dict.fromkeys(names, reason))
EXTENDED_DISTROS = ["Linux Mint", "Deepin", "Kali Linux", "Proxmox VE", "UOS", "Kylin"]


def row(name, status, detail, seconds=0):
    return {"name": name, "status": status, "seconds": seconds, "detail": detail}


def collect(suite, level, info, text, outcome):
    expected = DISTROS if suite == "compatibility" else GUEST + (DEEP if level == "L4" else [])
    tests = []
    source = text.splitlines()
    records = source if suite == "compatibility" else [line.removeprefix("XXTX_LAB_TEST\t")
                for line in source if line.startswith("XXTX_LAB_TEST\t")]
    by_name = {}
    for line in records:
        values = line.split("\t", 3)
        if len(values) != 4 or values[0] not in expected or values[0] in by_name:
            raise ValueError("unknown, ambiguous or malformed result")
        name, state, duration, detail = values
        if state not in {"PASS", "FAIL", "SKIP", "ERROR"} or not duration.isdecimal() or not detail.strip():
            raise ValueError("invalid result state, duration or detail")
        by_name[name] = row(name, state, detail, int(duration))
    if suite == "kernel-selftest":
        release, arch = info.get("kernelrelease"), info.get("arch")
        machine = {"amd64": "x86_64", "arm64": "aarch64"}.get(arch)
        if not release or not machine or any(source.count(f"XXTX_LAB_{marker} {release} {machine}") != 1
                                             for marker in ("ID", "END")):
            tests.append(row("guest-identity", "ERROR", "missing exact guest boot or completion identity"))
        else:
            tests.append(row("guest-identity", "PASS", f"{release} / {machine}"))
    if outcome != "success":
        tests.append(row("runner", "ERROR", f"input preparation or workload step: {outcome}"))
    for name in expected:
        tests.append(by_name.get(name) or row(name, "ERROR", "no completed test record"))
    if suite == "kernel-selftest" and level == "L4":
        tests.extend(row(k, "SKIP", reason) for k, reason in DEFERRED.items())
    if suite == "compatibility":
        tests.extend(row(n, "SKIP", "no authenticated distribution image selected") for n in EXTENDED_DISTROS)
    return tests


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", choices=("kernel-selftest", "compatibility"))
    parser.add_argument("out", type=Path)
    parser.add_argument("outcome")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    info_path = Path("bundle/build-info.json")
    info = json.loads(info_path.read_text()) if info_path.exists() else {}
    data = args.out / ("guest.log" if args.suite == "kernel-selftest" else "tests.tsv")
    text = data.read_text(errors="replace") if data.exists() else ""
    try:
        tests = collect(args.suite, os.environ["LEVEL"], info, text, args.outcome)
    except ValueError as error:
        tests = [row("result-integrity", "ERROR", str(error))]
    report = {"schema_version": 1, "suite": args.suite, "arch": os.environ["ARCH"],
              "profile": info.get("profile", os.environ["PROFILE"]), "version": info.get("version", os.getenv("VERSION", "")),
              "compiler": info.get("compiler", ""), "baseline": None, "environment": {
                  "level": os.environ["LEVEL"], "platform": "QEMU TCG" if args.suite == "kernel-selftest" else "native Docker",
                  "runner_image": os.getenv("ImageVersion", ""), "kernelrelease": info.get("kernelrelease", ""),
                  "build_commit": info.get("commit", ""), "test_commit": os.getenv("GITHUB_SHA", ""),
                  "input": info.get("benchmark_input", {"ref": os.getenv("GITHUB_RUN_ID", "")}),
                  "run": os.getenv("GITHUB_SERVER_URL", "") + "/" + os.getenv("GITHUB_REPOSITORY", "") + "/actions/runs/" + os.getenv("GITHUB_RUN_ID", "")},
              "tests": tests}
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    for t in tests:
        print(t["status"], t["name"], t["detail"])
    required = set(DISTROS if args.suite == "compatibility" else GUEST + ["guest-identity"])
    if os.environ["LEVEL"] == "L4" and args.suite == "kernel-selftest":
        required.add("ltp.getpid01")
    return int(any(t["status"] in {"FAIL", "ERROR"} or t["name"] in required and t["status"] != "PASS" for t in tests))


if __name__ == "__main__":
    sys.exit(main())
