#!/usr/bin/env python3
"""Run single-variable native Kbuild experiments inside a disposable job workspace."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PLAN = runpy.run_path(str(ROOT / "scripts/lab-build-plan.py"))
OBSERVE = runpy.run_path(str(ROOT / "scripts/kbuild-observe.py"))
SAMPLE = ["init/main.o", "kernel/time/"]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def version_line(binary):
    return subprocess.check_output([binary, "--version"], text=True).splitlines()[0]


def source_epoch(src):
    epoch = int((src / "Makefile").stat().st_mtime)
    stamp = datetime.fromtimestamp(epoch, timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    return {"SOURCE_DATE_EPOCH": str(epoch), "KBUILD_BUILD_TIMESTAMP": stamp}


def host_limit():
    cpus = int(subprocess.check_output(["nproc"], text=True))
    lines = Path("/proc/meminfo").read_text().splitlines()
    memory_kib = int(next(line.split()[1] for line in lines if line.startswith("MemAvailable:")))
    return min(2 * cpus, max(1, (memory_kib - 1048576) // 786432))


class BuildLab:
    def __init__(self, work, out):
        self.work = work
        self.out = out
        self.arch, self.profile, self.compiler = (os.environ[k] for k in ("ARCH", "PROFILE", "COMPILER"))
        self.stage, self.version = os.environ["STAGE"], os.environ["VERSION"]
        self.workload = "full" if self.stage in ("confirm", "full-matrix", "packaging") else os.environ["WORKLOAD"]
        self.rounds = 3 if self.stage == "full-matrix" else int(os.environ["REPEATS"])
        self.source = os.environ["SOURCE"]
        self.prior = os.environ.get("PRIOR")
        self.log = out / "setup.log"
        self.src = work / "active/linux"
        self.obj = self.src.parent / "out"
        self.src.parent.mkdir()
        self.source_cache = work / "archives"
        self.active = None
        self.limit = host_limit()
        self.env = {**os.environ, "LC_ALL": "C", "KBUILD_BUILD_USER": "xxtx", "KBUILD_BUILD_HOST": "kernel-lab",
                    "MAKEFILES": str(ROOT / "packaging/portable-host-tools.mk"),
                    "KBUILD_BUILD_VERSION": "1", "CCACHE_BASEDIR": str(self.src.parent), "CCACHE_COMPILERCHECK": "content",
                    "CCACHE_COMPRESS": "1", "CCACHE_COMPRESSLEVEL": "1", "CCACHE_MAXSIZE": "2G",
                    "CCACHE_DIR": str(work / "ccache"), "CCACHE_STATSLOG": str(work / "ccache.stats")}
        # GitHub and dpkg say amd64. Kbuild looks for arch/x86 when ARCH=x86_64.
        self.env["ARCH"] = {"amd64": "x86_64", "arm64": "arm64"}[self.arch]
        if self.compiler == "clang":
            self.env["LLVM"] = "1"
        self.report = dict(schema_version=1, suite="build-performance", stage=self.stage, arch=self.arch,
                           profile=self.profile, compiler=self.compiler, version=self.version, baseline=self.prior or None,
                           workload=self.workload, targets=SAMPLE if self.workload == "sample" else ["headers", "all", "bindeb-pkg"],
                           status="ERROR", run_id=int(os.environ["GITHUB_RUN_ID"]), commit=os.environ["GITHUB_SHA"],
                           environment=dict(machine=platform.machine(), kernel=platform.release(), processor=version_line(self.compiler),
                                            runner=os.environ.get("RUNNER_NAME"), image=os.environ.get("ImageVersion"),
                                            nproc=int(subprocess.check_output(["nproc"])), job_ceiling=self.limit,
                                            ccache=version_line("ccache"), dpkg=version_line("dpkg-deb")),
                           experiments=[], recommendations=[])
        mem = {line.split(":")[0]: int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
               if line.startswith(("MemTotal:", "MemAvailable:"))}
        cpu = json.loads(subprocess.check_output(["lscpu", "-J"], text=True, env={**os.environ, "LC_ALL": "C"}))
        self.report["environment"].update(memory_kib=mem["MemTotal"], available_kib_at_start=mem["MemAvailable"],
                                          disk_free_bytes_at_start=shutil.disk_usage(work).free, make=version_line("make"),
                                          cpu_model=next((r["data"] for r in cpu["lscpu"] if r["field"] == "Model name:"), None))
        if self.stage == "cache-integrity":
            self.report["targets"] = ["local cache repair", "compiler error propagation"]
        elif self.stage == "source":
            self.report["targets"] = ["verified source fetch and extraction"]
        self.source_urls = {self.version: self.source}
        self.candidate = None

    def persist(self):
        temporary = self.out / ".report.next"
        temporary.write_text(json.dumps(self.report, indent=2, ensure_ascii=False) + "\n")
        temporary.replace(self.out / "report.json")

    def run(self, command, env=None, cwd=None):
        with self.log.open("a") as stream:
            print("+ " + " ".join(str(x) for x in command), file=stream, flush=True)
            start = time.monotonic()
            subprocess.run(command, env=env or self.env, cwd=cwd or ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
            return round(time.monotonic() - start, 4)

    def fetch_source(self, version, dest, cache):
        (dest / "linux").mkdir(parents=True)
        elapsed = self.run(["bash", ROOT / "scripts/verified-source.sh", version, self.source_urls[version], dest],
                           {**self.env, "SOURCE_CACHE": str(cache)})
        reported = subprocess.check_output(["make", "-s", "kernelversion"], cwd=dest / "linux", env=self.env, text=True).strip()
        normalized = re.sub(r"^(\d+\.\d+)\.0(?=-rc\d+$|$)", r"\1", reported)
        if version not in (reported, normalized):
            raise ValueError("The authenticated source reports a different kernel version")
        return elapsed

    def switch(self, version):
        if self.active == version:
            return
        if self.active:
            self.src.rename(self.work / self.active / "linux")
        saved = self.work / version
        if not (saved / "linux").is_dir():
            self.fetch_source(version, saved, self.source_cache)
        (saved / "linux").rename(self.src)
        self.active = version

    def setup(self, version, env):
        self.switch(version)
        if self.obj.exists():
            shutil.rmtree(self.obj)
        self.obj.mkdir()
        config = self.work / version / (self.profile + ".config")
        env.update(source_epoch(self.src))
        env.update(KDEB_PKGVERSION=version.replace("-rc", "~rc") + "-1", KBUILD_OUTPUT=str(self.obj))
        preparation_env = {**env, "CCACHE_DISABLE": "1"}
        if not config.exists():
            self.run(["bash", ROOT / "scripts/configure-kernel.sh", self.arch, self.profile], preparation_env, self.src)
            shutil.copy2(self.obj / ".config", config)
            with config.open("rb") as source, gzip.open(self.out / f"config-{version}.gz", "wb") as dest:
                shutil.copyfileobj(source, dest)
        else:
            shutil.copy2(config, self.obj / ".config")
        arch = "x86_64" if self.arch == "amd64" else "arm64"
        make = ["make", "--no-print-directory", "-C", self.src, f"O={self.obj}", f"ARCH={arch}",
                f"CC={env['KERNEL_CC']}", "KBUILD_BUILD_VERSION=1"]
        self.run([*make, "olddefconfig", "prepare"], preparation_env)
        return make

    def compile(self, version, env, jobs, repeat_in_place=False, package=False):
        if jobs > self.limit:
            return dict(status="SKIP", reason=f"requested {jobs} jobs exceeds observed CPU/memory bound {self.limit}")
        make = self.setup(version, env)
        targets = SAMPLE if self.workload == "sample" else ["headers", "all"]
        command = [*make, f"-j{jobs}", *targets]
        if repeat_in_place:
            self.run(command, env)
            before = OBSERVE["object_state"](self.obj)
            old_hash = sha(self.obj / "init/main.o")
        stats = Path(env["CCACHE_STATSLOG"])
        stats.write_text("")
        cache_dir = Path(env["CCACHE_DIR"]) if env["KERNEL_CC"].startswith("ccache ") else None
        cache_before = int(subprocess.check_output(["du", "-sb", cache_dir]).split()[0]) if cache_dir else None
        elapsed = self.run(command, env)
        row = dict(status="PASS", elapsed_seconds=elapsed, compile_seconds=elapsed, jobs=jobs,
                   config_sha256=sha(self.obj / ".config"), objects=len(OBSERVE["object_state"](self.obj)),
                   sample_sha256=sha(self.obj / "init/main.o"))
        if repeat_in_place:
            after = OBSERVE["object_state"](self.obj)
            row["objects_reused"] = sum(before.get(name) == state for name, state in after.items())
            if before != after or old_hash != row["sample_sha256"]:
                raise ValueError("The second identical Kbuild invocation rebuilt objects")
        if package:
            for old in self.src.parent.glob("*.deb"):
                old.unlink()
            pack = self.run([*make, f"-j{jobs}", "bindeb-pkg"], env)
            release = (self.obj / "include/config/kernel.release").read_text().strip()
            self.run(["bash", ROOT / "scripts/check-packages.sh", self.src.parent, release, self.arch, env["KDEB_PKGVERSION"]], env)
            headers = self.src.parent / f"linux-headers-{release}_{env['KDEB_PKGVERSION']}_{self.arch}.deb"
            self.run(["python3", ROOT / "scripts/check-header-abi.py", headers], env)
            debs = sorted(self.src.parent.glob("*.deb"))
            row.update(package_seconds=pack, elapsed_seconds=round(elapsed + pack, 4),
                       package_bytes=sum(p.stat().st_size for p in debs), packages=[dict(name=p.name, bytes=p.stat().st_size) for p in debs])
        if env["KERNEL_CC"].startswith("ccache "):
            if not Path(env["CCACHE_DIR"]).is_dir():
                raise ValueError("The selected compiler did not populate the private ccache")
            cache = OBSERVE["cache_record"](stats)
            row.update(cache_hit_percent=cache["hit_percent"], ccache=cache, cache_bytes_at_start=cache_before,
                       cache_bytes=int(subprocess.check_output(["du", "-sb", env["CCACHE_DIR"]]).split()[0]))
        return row

    def prepare_cache(self, dim, value, env, jobs):
        cached = (dim in ("cache-size", "cache-compression", "cross-version") or
                  dim == "cache" and value != "disabled" or dim == "full-matrix" and value == "on")
        if cached:
            env["KERNEL_CC"] = "ccache " + self.compiler
            cache = Path(env["CCACHE_DIR"])
            if cache.exists() and dim != "full-matrix":
                shutil.rmtree(cache)
            cache.mkdir(exist_ok=True)
            if dim == "cache-size":
                env["CCACHE_MAXSIZE"] = value
            if dim == "cache-compression":
                env["CCACHE_COMPRESSLEVEL"] = value
            if dim == "cache" and value == "warm" or dim == "cache-size":
                self.compile(self.version, env, jobs)
            if dim == "cross-version" and value == "prior-version":
                self.compile(self.prior, env, jobs)

    def phase(self, dim, value):
        jobs = min(self.limit, 4)
        env = {**self.env, "KERNEL_CC": self.compiler, "KDEB_COMPRESS": "xz", "DPKG_DEB_COMPRESSOR_TYPE": "xz",
               "DPKG_DEB_COMPRESSOR_LEVEL": "6", "DPKG_DEB_THREADS_MAX": str(jobs)}
        if dim.startswith("package-"):
            return self.pack(dim, value, env)
        if dim == "source":
            archive = self.source_cache / f"linux-{self.version}.tar.xz"
            if value == "cached" and not archive.is_file():
                return dict(status="SKIP", reason="This upstream source has no reusable signed tarball cache")
            with tempfile.TemporaryDirectory(dir=self.work) as tmp:
                path = Path(tmp)
                secs = self.fetch_source(self.version, path, self.source_cache if value == "cached" else path / "fresh-cache")
                return dict(status="PASS", elapsed_seconds=secs, signer=(path / "upstream.fingerprint").read_text().strip())
        if dim == "cache-integrity":
            return self.check_cache(env)
        if dim == "confirm":
            return self.confirm(value)
        if dim == "jobs":
            jobs = int(value)
        self.prepare_cache(dim, value, env, jobs)
        return self.compile(self.version, env, jobs, dim == "incremental" and value == "reuse",
                            package=self.workload == "full")

    def pack(self, dim, value, env):
        stage = self.work / "image-staging"
        if not stage.exists():
            self.compile(self.version, env, min(4, self.limit), package=True)
            images = list(self.src.parent.glob("linux-image-*.deb"))
            if len(images) != 1:
                raise ValueError("Expected one real kernel image package")
            self.report["packaging_input"] = dict(name=images[0].name, sha256=sha(images[0]), bytes=images[0].stat().st_size)
            self.run(["dpkg-deb", "--raw-extract", images[0], stage], env)
        alg = value if dim == "package-format" else dim.split("-")[-1]
        level = value if dim.startswith("package-level-") else "6"
        threads = value if dim.startswith("package-threads-") else "1"
        dest = self.work / "candidate.deb"
        env.update(source_epoch(self.src))
        secs = self.run(["dpkg-deb", "--root-owner-group", f"-Z{alg}", f"-z{level}", f"--threads-max={threads}",
                         "--build", stage, dest], env)
        suffix = {"xz": "xz", "zstd": "zst", "gzip": "gz"}[alg]
        if f"data.tar.{suffix}" not in subprocess.check_output(["ar", "t", dest], text=True).splitlines():
            raise ValueError("Unexpected compressor in measured DEB")
        return dict(status="PASS", elapsed_seconds=secs, package_bytes=dest.stat().st_size, package_sha256=sha(dest),
                    compression=alg, level=int(level), threads_max=int(threads))

    def cache_result(self, scratch, env):
        files = []
        for entry in (scratch / "cache").rglob("*"):
            if not entry.is_file():
                continue
            with entry.open("rb") as f:
                if f.read(2) != bytes.fromhex("ccac"):
                    continue
            fields = subprocess.check_output(["ccache", "--inspect", entry], env=env, text=True)
            if any(line.startswith("Entry type:") and "(result)" in line for line in fields.splitlines()):
                files.append(entry)
        if len(files) != 1:
            raise ValueError("Isolated cache has no unique result entry")
        return files[0]

    def check_cache(self, env):
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            scratch = Path(tmp)
            env = {**env, "CCACHE_DIR": str(scratch / "cache")}
            code, obj = scratch / "fixture.c", scratch / "fixture.o"
            code.write_text("int kernel_lab(void) {return 42;}\n")
            command = ["ccache", self.compiler, "-c", code, "-o", obj]
            self.run(command, env)
            expected = sha(obj)
            entry = self.cache_result(scratch, env)
            self.run(["ccache", "--inspect", entry], env)
            entry.write_bytes(b"invalid local cache fixture\n")
            try:
                self.run(["ccache", "--inspect", entry], env)
            except subprocess.CalledProcessError:
                pass
            else:
                raise ValueError("ccache inspection did not detect the damaged fixture")
            obj.unlink()
            start = time.monotonic()
            try:
                self.run(command, env)
            except subprocess.CalledProcessError:
                self.run(command, {**env, "CCACHE_RECACHE": "1"})
            if sha(obj) != expected:
                raise ValueError("Cache repair changed the native object")
            code.write_text("#error deliberate_compiler_error\n")
            try:
                self.run(command, env)
            except subprocess.CalledProcessError as exc:
                return dict(status="PASS", elapsed_seconds=round(time.monotonic()-start, 4),
                            compiler_failure_exit_code=exc.returncode, object_sha256=expected)
            raise ValueError("The compiler failure was masked")

    def production_output(self, output):
        paths = [Path(line.removeprefix("directory=")).resolve() for line in output.read_text().splitlines()
                 if line.startswith("directory=")]
        if len(paths) != 1 or not paths[0].is_relative_to((ROOT / "artifact").resolve()):
            raise ValueError("Unexpected package output directory")
        return paths[0]

    def confirm(self, value):
        if not self.candidate.get("key"):
            return dict(status="SKIP", reason=self.candidate["reason"])
        knob = self.candidate["key"]
        controls = {"BUILD_JOBS": "auto", "CCACHE_MAXSIZE": "2G", "DEB_COMPRESSION": "compact", "USE_CCACHE": "true"}
        if knob not in controls:
            raise ValueError("Unsupported production setting")
        if knob == "USE_CCACHE" and self.candidate["setting"] == "cold":
            return dict(status="SKIP", reason="The production reference already enables ccache with an empty private cache")
        if value == "candidate":
            controls[knob] = self.candidate["value"]
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            output = Path(tmp) / "actions-output"
            env = {**self.env, **controls, "PROFILE": "generic", "EXPECTED_ARCH": self.arch,
                   "DEFER_VALIDATION": "false", "BOOT_TEST": "0", "CCACHE_DIR": str(Path(tmp) / "cache"),
                   "SOURCE_CACHE": str(self.source_cache), "GITHUB_OUTPUT": str(output)}
            if knob == "CCACHE_MAXSIZE" or (knob == "USE_CCACHE" and self.candidate["setting"] == "warm" and value == "candidate"):
                # Seed a private cache for this sample; neither the prewarm nor its packages enter the measurement.
                self.run(["bash", ROOT / "build_action.sh", self.version, self.source], env)
                seed = self.production_output(output)
                shutil.rmtree(seed)
                output.unlink()
            started = time.monotonic()
            self.run(["bash", ROOT / "build_action.sh", self.version, self.source], env)
            directory = self.production_output(output)
            measurement = time.monotonic() - started
            self.run(["bash", ROOT / "scripts/validate-kernel.sh", directory], {**env, "VERSION": self.version, "TEST_BOOT": "true"})
            info = json.loads((directory / "build-info.json").read_text())
            record = self.out / ("validated-" + self.log.stem + ".json")
            record.write_text(json.dumps(info, indent=2) + "\n")
            shutil.copy(directory / "SHA256SUMS", self.out / (self.log.stem + "-SHA256SUMS"))
            size = info["image_bytes"] + info["headers_bytes"]
            shutil.rmtree(directory)
            return dict(status="PASS", elapsed_seconds=round(measurement, 4), production_settings=controls, compile_seconds=info["compile_seconds"],
                        package_seconds=info["package_seconds"], package_bytes=size, jobs=info["parallel_jobs"],
                        measured_cache=info.get("ccache"),
                        qemu_boot=info["qemu_boot_passed"], compatibility=info["compatibility_passed"], validated_record=record.name)

    def execute(self):
        if subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip() != self.arch:
            raise ValueError("Measurement requires the requested native architecture")
        if self.stage == "cross-version":
            source = subprocess.check_output(["python3", ROOT / "get-newest-version.py", "exact", "--version", self.prior], text=True)
            self.source_urls[self.prior] = source.strip().split("\t")[1]
        if self.stage == "confirm":
            self.candidate = json.loads((Path(os.environ["RUNNER_TEMP"]) / "candidate.json").read_text())
            self.report["candidate"] = self.candidate
        if self.stage not in ("confirm", "cache-integrity"):
            self.switch(self.version)
            self.report["upstream_signer"] = (self.work / self.version / "upstream.fingerprint").read_text().strip()
        rounds = range(1, self.rounds + 1)
        if self.stage == "confirm":
            pair = int(os.environ["CACHE_CELL"].removeprefix("pair-"))
            if pair not in rounds:
                raise ValueError("Unexpected production confirmation pair")
            self.report["confirmation_pair"] = pair
            rounds = (pair,)
        for dim, settings in PLAN["dimensions"](self.stage, os.environ["CACHE_CELL"]).items():
            for n in rounds:
                for setting in settings if n % 2 else reversed(settings):
                    self.log = self.out / f"{dim}-{setting}-{n}.log"
                    row = dict(name=f"{dim} {setting}", dimension=dim, setting=setting, repeat=n, status="ERROR",
                               evidence=self.log.name, elapsed_seconds=None, cache_hit_percent=None, package_bytes=None)
                    self.report["experiments"].append(row)
                    self.persist()
                    try:
                        row.update(self.phase(dim, setting))
                    finally:
                        self.persist()
        self.report["recommendations"] = PLAN["recommendations"](self.report["experiments"])
        self.report["status"] = "PASS" if any(r["status"] == "PASS" for r in self.report["experiments"]) else "SKIP"


def main():
    out = ROOT / "lab-output"
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="xkernel-lab-") as temporary:
        lab = BuildLab(Path(temporary), out)
        lab.persist()
        try:
            lab.execute()
        except (ValueError, OSError, subprocess.CalledProcessError) as exc:
            outcome = "ERROR" if isinstance(exc, OSError) else "FAIL"
            lab.report.update(status=outcome, error=str(exc))
            rows = lab.report["experiments"]
            if not rows or rows[-1]["status"] != "ERROR":
                rows.append(dict(name="Experiment setup", evidence=lab.log.name))
            rows[-1].update(status=outcome, reason=str(exc))
            raise
        finally:
            lab.persist()
            for log in out.glob("*.log"):
                with log.open("rb") as source, gzip.open(str(log) + ".gz", "wb") as dest:
                    shutil.copyfileobj(source, dest)
                log.unlink()
            for row in lab.report["experiments"]:
                if (out / (row["evidence"] + ".gz")).exists():
                    row["evidence"] += ".gz"
            lab.persist()
            print(out / "report.json")


if __name__ == "__main__":
    main()
