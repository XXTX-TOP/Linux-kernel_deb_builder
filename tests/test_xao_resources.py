import importlib.util
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/xao"
RESOURCE = runpy.run_path(str(SCRIPTS / "resources.py"))
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    CACHE = runpy.run_path(str(SCRIPTS / "cache-inventory.py"))


class ResourceTests(unittest.TestCase):
    def test_cpu_bandwidth_and_missing_psi(self):
        before = dict(clock=10, total=5, idle=2, memory=1, disk_free=2, disk_read=0, disk_write=0, rx=0, tx=0,
                      cpu_psi=0, memory_psi=None, io_psi=0)
        after = dict(before, clock=12, total=15, idle=4, rx=4*1024**2, io_psi=1000000)
        row = dict(zip(RESOURCE["FIELDS"], RESOURCE["sample"](before, after, 10)))
        self.assertEqual((row["cpu_pct"], row["net_rx_mib_s"], row["memory_psi_pct"], row["io_psi_pct"]),
                         (80, 2, "", 50))

    def test_public_chart_rejects_unsorted_or_unbounded_data(self):
        lab = runpy.run_path(str(SCRIPTS.parent / "lab_records.py"))
        fields = list(lab["RESOURCE_FIELDS"])
        row = [1.0] * len(fields)
        series = {"fields": fields, "samples": [row]}
        self.assertEqual(lab["resource_series"](series), series)
        self.assertIsNone(lab["resource_series"](dict(series, samples=[row] * 121)))
        self.assertIsNone(lab["resource_series"](dict(series, samples=[row, [0.0] * len(fields)])))
        self.assertIsNone(lab["resource_series"](dict(series, samples=[[float("nan")] * len(fields)])))

    def test_only_owned_stale_pr_caches_are_eligible(self):
        now = datetime(2026, 11, 29, tzinfo=timezone.utc)
        row = dict(key="obj-v2-abc", ref="refs/pull/42/merge", last_accessed_at="2026-11-01T00:00:00Z")
        select = CACHE["candidate"]
        self.assertEqual(select(row, now, 7), 42)
        for change in ({"key": "unrelated"}, {"ref": "refs/heads/triple"}, {"last_accessed_at": now.isoformat()}):
            self.assertIsNone(select(dict(row, **change), now, 7))

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "Workflow tests use PyYAML")
    def test_logged_ecosystem_install_propagates_the_original_failure(self):
        import yaml

        workflow = SCRIPTS.parents[1] / ".github/workflows/ecosystems.yml"
        job = yaml.safe_load(workflow.read_text())["jobs"]["validate"]
        step = next(step for step in job["steps"] if step.get("id") == "install")
        args = ["bash", "-e"]
        if step.get("shell") == "bash":
            args.extend(["-o", "pipefail"])
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp, "scripts/ecosystems/build.sh")
            script.parent.mkdir(parents=True)
            script.write_text("echo failed-at-installation; exit 19\n")
            result = subprocess.run([*args, "-c", step["run"]], cwd=tmp,
                                    env=dict(os.environ, ECOSYSTEM="alpine"), capture_output=True)
            self.assertEqual(result.returncode, 19)
            self.assertEqual(Path(tmp, "results/build.log").read_text(), "failed-at-installation\n")

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "PyYAML required by the workflow lint job")
    def test_native_steps_are_checked_before_flattening(self):
        normalize = runpy.run_path(str(SCRIPTS / "workflow-lint.py"))["normalize"]
        make = lambda steps: {"jobs": {"check": {"steps": steps}}}
        result = normalize(make([{"id": "monitor", "run": "true", "background": True},
                                 {"parallel": [{"run": "false"}, {"uses": "org/action@v1"}]}, {"wait": "monitor"}]))
        self.assertEqual(len(result["jobs"]["check"]["steps"]), 3)
        with self.assertRaises(ValueError):
            normalize(make([{"wait": "missing"}]))
        with self.assertRaises(ValueError):
            normalize({"cache-mode": "public", "jobs": {}})


if __name__ == "__main__":
    unittest.main()
