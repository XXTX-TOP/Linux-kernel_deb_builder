import json
import runpy
import unittest
from pathlib import Path


lib = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/deployments/verify.py"))
verify = lib["verify"]


class DeploymentTrialTests(unittest.TestCase):
    def test_rollback_must_restore_same_kernel_and_deployment(self):
        for kind, prefix in (("bootc", "sha256:"), ("nixos", "/nix/store/")):
            def identity(letter):
                return prefix + (letter * 64 if kind == "bootc" else letter * 32 + "-nixos-system")
            base, project = identity("a"), identity("b")
            template = f"XXTX_DEPLOY base 6.1 {base}\nXXTX_DEPLOY updated 7.3 {project}\nXXTX_DEPLOY rollback 6.1 {base}"
            self.assertEqual(len(verify(template, "7.3", kind)), 3)
            for log in (template.replace("rollback 6.1", "rollback 7.3"), template.replace(project, base),
                        template.replace("updated", "base"), template[:-7], template + "\n" + template):
                with self.assertRaises(ValueError):
                    verify(log, "7.3", kind)

    def test_reporting_does_not_assign_a_boot_or_phase_timing_when_no_receipts_exist(self):
        failed = lib["report"]([], "7.3", "bootc", None)
        self.assertEqual([(t["status"], t["seconds"]) for t in failed["tests"]], [("ERROR", None)])
        complete = lib["report"]([("base", "6.1", "original"), ("updated", "7.3", "candidate"),
                                  ("rollback", "6.1", "original")], "7.3", "nixos", 149)
        self.assertEqual([t["seconds"] for t in complete["tests"]], [None, None, None, 149])

    def test_pages_refresh_tracks_the_actual_deployment_workflow_name(self):
        root = Path(__file__).resolve().parents[1]
        path = root / ".github/workflows/deployment-trials.yml"
        name = next(line.removeprefix("name: ") for line in path.read_text().splitlines() if line.startswith("name: "))
        pages = (path.parent / "pages.yml").read_text().splitlines()
        listed = next(line.split("workflows: ", 1)[1] for line in pages if line.strip().startswith("workflows: "))
        self.assertIn(name, json.loads(listed))
        self.assertIn(path.name, runpy.run_path(str(root / "scripts/lab_records.py"))["WORKFLOWS"])
