import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'scripts/formats/validate.py'
spec = importlib.util.spec_from_file_location('format_inputs', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FormatInputTests(unittest.TestCase):
    def test_rejects_escape_and_unlisted_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for line, complaint in (('0'*64+'  ./rpm/../outside.rpm\n', 'Invalid format checksum'),
                                     ('', 'Unlisted')):
                (root/'SHA256SUMS').write_text(line)
                (root/'extra.rpm').write_bytes(b'')
                with self.assertRaisesRegex(ValueError, complaint):
                    module.validate(root, 'amd64')


    def test_signing_requires_completed_install_and_removal_for_the_expected_kernel(self):
        info = dict(arch="arm64", version="7.3.7", kernelrelease="7.3.7-arm64-xxtxtop")
        record = dict(schema_version=1, arch="arm64", version="7.3.7", environment="pinned-image",
                      suite="RPM installation", tests=[dict(name="openEuler", status="PASS", seconds=61)])
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp)
            (report / "report.json").write_text(json.dumps(record))
            for truncated in ("", "Complete!\n", "XXTX_RPM_VERIFIED 7.3.6-arm64-xxtxtop\n"):
                (report / "install.log").write_text(truncated)
                with self.assertRaisesRegex(ValueError, "Missing completed"):
                    module.validate_install(report, "arm64", "openEuler", "pinned-image", info)
            (report / "install.log").write_text("XXTX_RPM_VERIFIED " + info["kernelrelease"] + "\n")
            module.validate_install(report, "arm64", "openEuler", "pinned-image", info)
            for wrong in (("amd64", "openEuler", "pinned-image"), ("arm64", "Anolis", "pinned-image"),
                          ("arm64", "openEuler", "different-image")):
                with self.assertRaisesRegex(ValueError, "Unexpected installation"):
                    module.validate_install(report, *wrong, info)
