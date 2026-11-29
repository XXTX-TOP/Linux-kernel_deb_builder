import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PLAN = runpy.run_path(str(ROOT / "scripts/lab-build-plan.py"))
LAB = runpy.run_path(str(ROOT / "scripts/lab-build.py"))
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    CONFIRM = runpy.run_path(str(ROOT / "scripts/lab-confirm-input.py"))


class BuildLabTests(unittest.TestCase):
    def test_warm_confirmation_baseline_uses_actual_enabled_production_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            lab = LAB['BuildLab'].__new__(LAB['BuildLab'])
            lab.work, lab.source_cache = Path(temp), Path(temp) / 'downloads'
            lab.env, lab.version, lab.source, lab.arch = {}, '7.3.6', 'source', 'amd64'
            lab.candidate = dict(key='USE_CCACHE', value='true', setting='warm')

            def observe(command, env):
                self.assertEqual(env['USE_CCACHE'], 'true')
                self.assertFalse(Path(env['CCACHE_DIR']).exists())
                raise RuntimeError('observed first build')

            lab.run = observe
            with self.assertRaisesRegex(RuntimeError, 'observed first build'):
                lab.confirm('production')
            lab.candidate['setting'] = 'cold'
            self.assertEqual(lab.confirm('candidate')['status'], 'SKIP')

    def test_authenticated_source_matches_release_candidate_makefile_version(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            lab = LAB["BuildLab"].__new__(LAB["BuildLab"])
            lab.env, lab.source_urls = {**os.environ, "ARCH": "x86_64"}, {"7.4-rc2": "checked-by-verified-source.sh"}

            def verified_source(command, env):
                (command[-1] / "linux/Makefile").write_text('kernelversion:\n\t@test "$(ARCH)" = x86_64\n\t@echo 7.4.0-rc2\n')
                return 1.0

            lab.run = verified_source
            with patch.dict(os.environ, ARCH="amd64"):
                self.assertEqual(lab.fetch_source("7.4-rc2", work / "test", work / "cache"), 1.0)
            lab.source_urls["7.4-rc1"] = "incorrect-source"
            with self.assertRaisesRegex(ValueError, "different kernel version"):
                lab.fetch_source("7.4-rc1", work / "wrong", work / "cache")

    def test_confirmation_only_accepts_available_production_knobs(self):
        select = CONFIRM["production_setting"]
        self.assertEqual(select("jobs", "6"), ("BUILD_JOBS", "6"))
        self.assertEqual(select("package-level-zstd", "3"), ("DEB_COMPRESSION", "fast"))
        self.assertEqual(select("cache-size", "2G"), ("CCACHE_MAXSIZE", "2G"))
        for setting in [("jobs", "2"), ("cache-size", "512M"), ("package-format", "gzip"), ("cache-compression", "-1")]:
            self.assertIsNone(select(*setting))

    def test_confirmation_rejects_fork_before_reading_any_artifact(self):
        as_api = [{"default_branch": "main", "id": 1},
                  {"path": ".github/workflows/build-benchmark.yml", "event": "workflow_dispatch", "head_branch": "main",
                   "head_repository": {"id": 2}, "conclusion": "success", "id": 10}]
        def get(repo, path):
            return as_api.pop(0)
        confirm = CONFIRM["candidate"]
        with patch.dict(os.environ, GITHUB_REPOSITORY="o/r"), patch.dict(confirm.__globals__, api=get):
            with self.assertRaisesRegex(ValueError, "default-branch"):
                confirm(10, "amd64", "gcc", "7.3.6")
        self.assertEqual(as_api, [])

    def test_optional_full_matrix_is_sixteen_native_settings(self):
        cells = PLAN["plan"]("full-matrix", "all", "all", "all", "full")["include"]
        self.assertEqual(len(cells), 16)
        self.assertEqual(len({tuple(row.values()) for row in cells}), 16)
        self.assertEqual(len(PLAN["plan"]("demo", "all", "minimal", "gcc", "sample")["include"]), 2)

    def test_production_confirmation_keeps_each_baseline_and_candidate_on_the_same_runner(self):
        plan = PLAN["plan"]("confirm", "all", "minimal", "gcc", "full", 3)["include"]
        self.assertEqual(len(plan), 6)
        for arch in ("amd64", "arm64"):
            self.assertEqual({r["cache"] for r in plan if r["arch"] == arch}, {"pair-1", "pair-2", "pair-3"})
        self.assertTrue(all(r["profile"] == "generic" for r in plan))
        self.assertEqual(PLAN["dimensions"]("confirm", "pair-2"), {"confirm": ["production", "candidate"]})

    def test_recommendation_demands_repeated_evidence(self):
        rows = [dict(dimension="jobs", setting=v, repeat=i, elapsed_seconds=t, status="PASS")
                for i, a, b in [(1, 8.0, 6.0), (2, 8.0, 6.5)] for v, t in [("4", a), ("5", b)]]
        calc = PLAN["recommendations"]
        self.assertEqual(calc(rows)[0]["setting"], "5")
        self.assertEqual(calc(rows[:-1]), [])
        rows[-1]["elapsed_seconds"] = 9
        self.assertEqual(calc(rows)[0]["status"], "SKIP")
        for r in rows:
            r.update(dimension="cache-size", cache_bytes=100)
        self.assertIsNone(calc(rows)[0]["setting"])

    def test_sample_uses_real_make_process_and_does_not_change_objects_on_repeat(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work)
            lab = LAB["BuildLab"].__new__(LAB["BuildLab"])
            lab.work, lab.src, lab.obj = p, p / "active/linux", p / "active/out"
            lab.version, lab.active, lab.limit, lab.log = "7.3.6", "7.3.6", 4, p / "raw.log"
            lab.workload, lab.arch, lab.profile = "sample", "amd64", "minimal"
            lab.env = {**os.environ, "LC_ALL": "C", "KERNEL_CC": "cc", "CCACHE_STATSLOG": str(p / "stats")}
            (lab.src / "kernel/time").mkdir(parents=True)
            (p / lab.version).mkdir()
            (p / lab.version / "minimal.config").write_text("CONFIG_FIXTURE=y\n")
            (lab.src / "main.c").write_text("int fixture(void) {return 1;}\n")
            (lab.src / "clock.c").write_text("int timing(void) {return 2;}\n")
            (lab.src / "Makefile").write_text(
                ".PHONY: olddefconfig prepare init/main.o kernel/time/\n"
                "olddefconfig prepare:\n\t@mkdir -p $(O)/init $(O)/kernel/time\n"
                "init/main.o: $(O)/init/main.o\nkernel/time/: $(O)/kernel/time/clock.o\n"
                "$(O)/init/main.o: main.c\n\t$(CC) -c $< -o $@\n"
                "$(O)/kernel/time/clock.o: clock.c\n\t$(CC) -c $< -o $@\n")
            row = lab.compile(lab.version, lab.env, 2, repeat_in_place=True)
            self.assertEqual((row["status"], row["objects_reused"], row["objects"]), ("PASS", 2, 2))
            self.assertTrue(row["sample_sha256"])
            self.assertEqual(json.loads(json.dumps(row))["jobs"], 2)
            self.assertEqual(lab.compile(lab.version, lab.env, 8)["status"], "SKIP")
