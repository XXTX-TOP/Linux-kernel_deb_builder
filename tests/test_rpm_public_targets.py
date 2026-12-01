import json
import re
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
