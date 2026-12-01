"""Measure one clean, native Kbuild sample inside one isolated container."""
import hashlib
import json
import os
import runpy
import shutil
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parents[1]
# Reuse the exact object set used by the existing Lab build comparisons.
TARGETS = runpy.run_path(str(HERE / "lab-build.py"))["SAMPLE"]


def run(cmd, **kwargs):
    return subprocess.run(cmd, check=True, **kwargs)


def output(cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT).strip()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def toolchain(case, variant, n):
    make = "make"
    cc = "gcc-14"
    options = []
    old = "/opt/bookworm/bin/"
    extra = {}
    if case == "T16":
        build = Path("/work/make-replica")
        build.mkdir()
        run(["/opt/make-source/configure", "--disable-nls", "--without-guile"], cwd=build,
            env={**os.environ, "CFLAGS": "-O2", "CC": "gcc-14"})
        run(["make", "-j" + n], cwd=build)
        make = str(build / "make")
        extra["host_make_sha256"] = sha(make)
    if case == "T09" and variant == "bookworm":
        make = old + "make"
    if case == "T14":
        make = f"/opt/make-{variant}/bin/make"
        extra["host_cflags"] = Path(f"/opt/make-{variant}/flags").read_text().strip()
        options.append("HOSTCFLAGS=" + extra["host_cflags"])
    if case == "T13" and variant == "bookworm":
        options += [f"{key}={old}{tool}" for key, tool in
                    (("LD", "ld.bfd"), ("AR", "ar"), ("NM", "nm"), ("STRIP", "strip"),
                     ("OBJCOPY", "objcopy"), ("OBJDUMP", "objdump"), ("READELF", "readelf"))]
        cc += " -B" + old
    if case == "T15":
        cc = "ccache gcc-13" if variant == "cold-gcc13" else "ccache gcc-14"
    if case == "T10":
        cc = variant.split("-")[0] + " gcc-14"
    return make, cc, options, extra


def reset_cache(cc):
    cache = cc.split()[0]
    if cache == "ccache":
        run(["ccache", "-z"])
    elif cache == "sccache":
        available = subprocess.run(["sccache", "--show-stats"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if available.returncode:
            run(["sccache", "--start-server"])
        run(["sccache", "--zero-stats"])
    return cache


def measure(case, variant, cmd, recorded):
    if case == "diagnostic":
        cmd = (["perf", "stat", "-o", str(recorded / "counters.txt"), "-e",
                "task-clock,cycles,instructions,context-switches", "--"] if variant == "perf"
               else ["strace", "-f", "-c", "-o", str(recorded / "syscalls.txt"), "--"]) + cmd
    start = time.monotonic()
    if case == "diagnostic":
        with (recorded / "diagnostic.log").open("w") as log:
            measured = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    else:
        measured = subprocess.run(cmd)
    elapsed = time.monotonic() - start
    if measured.returncode:
        counters = recorded / "counters.txt"
        if case == "diagnostic":
            message = (recorded / "diagnostic.log").read_text()[-1200:]
            if counters.exists():
                message += counters.read_text()[-1000:]
            if any(word in message.lower() for word in ("permission", "not supported", "not counted", "not permitted", "access")):
                (recorded / "result.json").write_text(json.dumps(dict(status="SKIP", seconds=0, detail=message[:1500])))
                return
        raise subprocess.CalledProcessError(measured.returncode, cmd)
    return elapsed


def measure_build(case, variant, work, source, config, recorded, cache_dir):
    obj = work / "out"
    obj.mkdir(parents=True)
    arch = os.environ["ARCH"]
    n = os.environ["JOBS"]
    os.environ.update(KBUILD_BUILD_USER="xxtx", KBUILD_BUILD_HOST="xolt", KBUILD_BUILD_VERSION="1",
                      KBUILD_BUILD_TIMESTAMP="1970-01-01 00:00:00 UTC", SOURCE_DATE_EPOCH="0",
                      CCACHE_COMPILERCHECK="content", CCACHE_DIR=str(cache_dir / "ccache"), CCACHE_MAXSIZE="512M",
                      SCCACHE_DIR=str(cache_dir / "sccache"), SCCACHE_CACHE_SIZE="512M", SCCACHE_IDLE_TIMEOUT="0")
    make, cc, options, extra = toolchain(case, variant, n)
    old = "/opt/bookworm/bin/"
    common = [make, "--no-print-directory", "-C", str(source), f"O={obj}", "ARCH=" +
              ("arm64" if arch == "arm64" else "x86_64"), f"-j{n}", "CC=" + cc, *options]
    shutil.copy2(config, obj / ".config")
    run([*common, "olddefconfig", "prepare"])
    cmd = [*common, *TARGETS]
    if case == "T12":
        run([*common, "KCFLAGS=-g", "init/main.o"])
        tool = old + "pahole" if variant == "bookworm" else "pahole"
        sample = obj / "init/main.o"
        cmd = [tool, "-J", str(sample)]
        extra["pahole_version"] = output([tool, "--version"])
    scope = "BTF encoding of init/main.o" if case == "T12" else "Kbuild init/main.o and kernel/time/"
    extra.update(make_version=output([make, "--version"]).splitlines()[0],
                 compiler=output([cc.split()[-1] if cc.startswith(("ccache", "sccache")) else cc.split()[0], "--version"]).splitlines()[0],
                 workload=scope, jobs=int(n), filesystem=output(["stat", "-f", "-c", "%T", str(work)]))
    if case == "T13":
        linker = old + "ld.bfd" if variant == "bookworm" else "ld.bfd"
        extra["binutils"] = output([linker, "--version"]).splitlines()[0]
    cache = reset_cache(cc)
    elapsed = measure(case, variant, cmd, recorded)
    if elapsed is None:
        return
    if case == "T12":
        if ".BTF" not in output(["readelf", "-SW", str(obj / "init/main.o")]):
            raise ValueError("Pahole did not produce a BTF section")
    if case == "T13":
        link_start = time.monotonic()
        run([linker, "-r", "-o", str(obj / "linked.o"), str(obj / "init/main.o"),
             str(obj / "kernel/time/time.o")])
        extra["link_seconds"] = time.monotonic() - link_start
        extra["linked_sha256"] = sha(obj / "linked.o")
    sample = obj / "init/main.o"
    extra["object_sha256"] = sha(sample)
    if case == "T16":
        machine_code = subprocess.check_output(["objdump", "-d", str(sample)])
        extra["disassembly_sha256"] = hashlib.sha256(machine_code).hexdigest()
        (recorded / "readelf.txt").write_text(output(["readelf", "-h", str(sample)]) + "\n")
    if cache == "ccache":
        extra["cache_stats"] = output(["ccache", "--print-stats"])
    if cache == "sccache":
        extra["cache_stats"] = output(["sccache", "--show-stats", "--stats-format", "json"])
    (recorded / "result.json").write_text(json.dumps(dict(status="PASS", seconds=elapsed,
        official_timing=case != "diagnostic", detail=extra), indent=2) + "\n")


if __name__ == "__main__":
    measure_build(*sys.argv[1:3], Path("/work"), Path("/source"), Path("/inputs/kernel.config"),
                  Path("/evidence"), Path("/cache"))
