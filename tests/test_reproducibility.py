import contextlib
import io
import json
import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

tool = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/lab/reproducibility.py"))


class ReproducibilityTests(unittest.TestCase):
    def test_no_package_or_member_can_disappear_silently(self):
        for second, expected in [({"image.deb": "abc", "image.deb/control/x": "x"}, "PASS"),
                                 ({"image.deb": "abc"}, "FAIL"), (None, "ERROR")]:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for replica, data in [("a", {"image.deb": "abc", "image.deb/control/x": "x"}), ("b", second)]:
                    if data:
                        base = root / ("repro-" + replica)
                        base.mkdir()
                        (base / "manifest.json").write_text(json.dumps(data))
                with patch.dict(os.environ, ARCH="amd64", PROFILE="minimal", VERSION="7.3.6", IMAGE="sha256:test",
                                GITHUB_SHA="a" * 40), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(tool["compare"](root, root / "out"), expected == "PASS")
                report = json.loads((root / "out/report.json").read_text())
                self.assertEqual(report["tests"][0]["status"], expected)
                if expected == "FAIL":
                    self.assertIn("image.deb/control/x", (root / "out/differences.jsonl").read_text())
