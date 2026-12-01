import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class PublicTargets(unittest.TestCase):
    def test_matrix_runs_each_pinned_native_rpm_and_pacman_client(self):
        matrix = (ROOT / ".github/workflows/formats-public.yml").read_text()
        actual = re.findall(r"\{arch: (\w+), distro: ([\w.-]+)\}", matrix)
        expected = [("amd64", "pacman")]
        for filename in ("rpm-targets.json", "public-rpm-targets.json"):
            catalog = json.loads((ROOT / "scripts/formats" / filename).read_text())
            for distro, arches in catalog.items():
                self.assertEqual(len(arches), len(set(arches.values())))
                for arch, image in arches.items():
                    self.assertIn(arch, ("amd64", "arm64"))
                    self.assertRegex(image, r"^[\w./-]+@sha256:[0-9a-f]{64}$")
                    expected.append((arch, distro))
        self.assertCountEqual(actual, expected)

    def test_rpm_verification_only_accepts_depmod_timestamp_changes_without_regeneration(self):
        with tempfile.TemporaryDirectory() as directory:
            rpm = Path(directory, "rpm")
            rpm.write_text('#!/bin/sh\nprintf "%s\\n" "$DIFFERENCE"\nexit 1\n')
            rpm.chmod(0o755)
            cases = (
                (".......T.    /usr/lib/modules/1.2/modules.dep", True),
                (".......T.    /usr/lib/modules/1.2/kernel/module.ko", False),
                (".M.....T.    /usr/lib/modules/1.2/modules.dep", False),
                ("..5....T.    /usr/lib/modules/1.2/kernel/module.ko", False),
            )
            for difference, allowed in cases:
                with self.subTest(difference=difference):
                    result = subprocess.run(
                        ["bash", str(ROOT / "scripts/formats/rpm-verify.sh"), "1.2"],
                        env={**os.environ, "PATH": directory + ":" + os.environ["PATH"], "DIFFERENCE": difference},
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode == 0, allowed)
