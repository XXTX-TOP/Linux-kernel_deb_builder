import runpy
import unittest
from pathlib import Path

METRICS = runpy.run_path(str(Path(__file__).resolve().parents[1] / ".github/quality/python_metrics.py"))


class PythonQualityTests(unittest.TestCase):
    def test_zero_execution_is_counted_and_targets_use_unrounded_totals(self):
        def stats(covered, total):
            return {"summary": {"covered_lines": covered, "num_statements": total}}

        paths = ["src/kernel_builder/a.py", "scripts/example.py", "unused-tool"]
        report = {"files": dict(zip(paths, [stats(9, 10), stats(7991, 9900), stats(0, 90)]))}
        summary, success = METRICS["summarize"](report, paths, [])
        self.assertTrue(success)
        self.assertIn("8000 / 10000", summary)
        self.assertFalse(METRICS["summarize"](report, paths, ["complex"])[1])
        report["files"][paths[1]] = stats(7990, 9900)
        self.assertFalse(METRICS["summarize"](report, paths, [])[1])
        report["files"][paths[1]] = stats(9900, 9900)
        report["files"][paths[0]] = stats(8, 10)
        self.assertFalse(METRICS["summarize"](report, paths, [])[1])

    def test_inventory_includes_extensionless_entrypoints_and_unimported_scripts(self):
        paths = METRICS["tracked_python"]()
        for name in ("packaging/xkernel/xkernel", "scripts/xolt/timed-ld", "openwrt/build.py",
                     "legacy/version_viewer.py"):
            self.assertIn(name, paths)
        self.assertFalse(any(p.startswith(("legacy/history/", "tests/")) for p in paths))
