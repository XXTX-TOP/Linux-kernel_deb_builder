import copy
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BENCH = runpy.run_path(str(ROOT / "scripts/bench-input.py"))


def record():
    return dict(version="7.3.5", arch="amd64", profile="minimal", compiler="gcc 13.3",
                source="https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.5.tar.xz",
                upstream_signer="647F28654894E3BD457199BE38DBBDC86092693E",
                deb_version="7.3.5-77", kernelrelease="7.3.5-amd64-xxtxtop-minimal",
                commit="a" * 40, tested_commit="b" * 40, qemu_boot_passed=True, compatibility_passed=True)


class EvidenceTests(unittest.TestCase):
    def test_artifact_selection_distinguishes_validation_arch_and_profile(self):
        def artifact(name, expired=False):
            return {"name": name, "expired": expired, "digest": "sha256:" + "1" * 64}
        wanted = artifact("linux-7.3.5-amd64-minimal")
        rows = [artifact("raw-linux-7.3.5-amd64-minimal"), artifact("linux-7.3.5-amd64"),
                artifact("linux-7.3.5-arm64-minimal"), artifact(wanted["name"], True), wanted]
        self.assertEqual(BENCH["validated_artifact"]([{"artifacts": rows}], "amd64", "minimal"), wanted)
        for candidates in (rows[:-1], rows + [wanted], [dict(wanted, digest=None)]):
            with self.assertRaises((ValueError, TypeError)):
                BENCH["validated_artifact"]([{"artifacts": candidates}], "amd64", "minimal")

    def test_requires_successful_native_validation(self):
        job = {"name": "kernel / Validate 7.3.5 · amd64", "head_sha": "a" * 40,
               "conclusion": "success", "labels": ["ubuntu-24.04"]}
        check = BENCH["native_success"]
        self.assertTrue(check([{"jobs": [job]}], "7.3.5", "amd64", job["head_sha"]))
        for change in ({"conclusion": "cancelled"}, {"labels": ["ubuntu-24.04-arm"]}, {"head_sha": "b" * 40}):
            self.assertFalse(check([{"jobs": [dict(job, **change)]}], "7.3.5", "amd64", job["head_sha"]))

    def test_metadata_requires_matching_upstream_signer_boot_and_both_distributions(self):
        item = record()
        release = item["kernelrelease"]
        boot = f"XXTX_BOOT_OK {release} x86_64\r\n"
        passed = f"Install, initramfs, external module and purge passed: linux-image-{release} 7.3.5-77 (amd64)"
        logs = [f"Testing {distro} (sha256:{'0' * 64}) on amd64\n{passed}"
                for distro in ("debian:trixie-slim", "ubuntu:24.04")]
        def verify(obj, startup=boot, log="\n".join(logs)):
            BENCH["verify"](obj, "7.3.5", "amd64", "minimal", startup, log)
        verify(item)
        for change in (dict(upstream_signer="C" * 40), dict(source="https://example.org/linux.tar.xz"),
                       dict(qemu_boot_passed=False), dict(compatibility_passed=False), dict(version="7.3.6")):
            with self.assertRaises(ValueError):
                verify(dict(item, **change))
        for startup, log in ((boot.replace("x86_64", "aarch64"), "\n".join(logs)), (boot, logs[0])):
            with self.assertRaises(ValueError):
                verify(item, startup, log)

    def test_comparison_requires_different_versions_and_equal_build_settings(self):
        a = record()
        b = dict(a, version="7.3.6")
        BENCH["check_pair"](a, b)
        for change in (dict(profile="generic"), dict(arch="arm64"), dict(compiler="clang"),
                       dict(version=a["version"]), dict(kernelrelease="7.3.6-amd64-xxtxtop-custom")):
            with self.assertRaises(ValueError):
                BENCH["check_pair"](a, dict(b, **change))

    @unittest.skipUnless(shutil.which("jq"), "the shared GitHub response filter uses jq")
    def test_recovery_and_benchmark_run_origin_filter(self):
        run = dict(id=42, repository={"id": 7}, head_repository={"id": 7}, head_branch="triple",
                   workflow_id=12, path=".github/workflows/build.yml", head_sha="a" * 40, event="workflow_dispatch")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gh = root / "gh"
            gh.write_text('#!/bin/sh\ncase "$2" in */actions/workflows/build.yml) echo 12 ;; '
                          '*/actions/runs/42) cat "$DATA" ;; *) echo \'{"default_branch":"triple","id":7}\' ;; esac\n')
            gh.chmod(0o755)
            data = root / "run.json"
            env = dict(os.environ, DATA=str(data), GITHUB_REPOSITORY="o/r", PATH=td + ":" + os.environ["PATH"])
            script = str(ROOT / "scripts/trusted-artifact.sh")
            for change, ok in [({}, True), (dict(head_repository={"id": 8}), False), (dict(head_branch="pr"), False),
                               (dict(workflow_id=77), False), (dict(event="pull_request_target"), False)]:
                data.write_text(json.dumps(dict(copy.deepcopy(run), **change)))
                result = subprocess.run(["bash", script, "run", "42"], env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, ok)
