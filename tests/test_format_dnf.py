import os
import subprocess
import tempfile
import unittest
from pathlib import Path

INSTALL = Path(__file__).resolve().parents[1] / "scripts/formats/dnf-install.sh"


class DnfInstallTests(unittest.TestCase):
    def arguments(self, distro, project_repo, *args):
        with tempfile.TemporaryDirectory() as directory:
            stub = Path(directory) / "dnf"
            stub.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
            stub.chmod(0o755)
            env = dict(os.environ, PATH=directory + os.pathsep + os.environ["PATH"])
            return subprocess.check_output(
                ["bash", str(INSTALL), distro, project_repo, *args], env=env, text=True
            ).splitlines()

    def test_euler_limits_vendor_metadata_and_preserves_signature_checks(self):
        for project in ("xxtx", "xxtx-amd64", "xxtx-arm64"):
            with self.subTest(project=project):
                args = self.arguments("openEuler-24.03-LTS-SP3", project, "install", "kernel-test")
                self.assertIn("--disablerepo=*", args)
                self.assertEqual(
                    [arg for arg in args if arg.startswith("--enablerepo=")],
                    ["--enablerepo=OS", "--enablerepo=update", "--enablerepo=" + project],
                )
                for repo in ("OS", "update"):
                    prefix = f"--setopt={repo}.baseurl="
                    candidates, = (arg.removeprefix(prefix) for arg in args if arg.startswith(prefix))
                    urls = candidates.split()
                    self.assertEqual(len(set(urls)), 3)
                    self.assertTrue(all(url.startswith("https://") and
                                        url.endswith(f"/openEuler-24.03-LTS-SP3/{repo}/$basearch/")
                                        for url in urls))
                    self.assertIn(f"--setopt={repo}.gpgcheck=1", args)
                self.assertFalse(any("gpgcheck=0" in arg for arg in args))
                self.assertEqual(args[-2:], ["install", "kernel-test"])

    def test_other_distributions_keep_their_image_configuration(self):
        self.assertEqual(self.arguments("Anolis-23", "xxtx", "install", "gcc"),
                         ["-y", "install", "gcc"])
