import runpy
import unittest
from pathlib import Path


verify = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/deployments/verify.py"))["verify"]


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
