import base64
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

verify = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/images/boot-probe.py"))["verify_secure_boot"]


class SecureBootTests(unittest.TestCase):
    def test_requires_enforcement_and_completed_enrollment(self):
        for secure, setup in ((1, 0), (0, 0), (1, 1), (2, 0)):
            encoded = [base64.b64encode(bytes((7, 0, 0, 0, flag))).decode() for flag in (secure, setup)]
            with self.subTest(secure=secure, setup=setup), patch.dict(
                    verify.__globals__, guest=lambda *args: encoded.pop(0)):
                if (secure, setup) == (1, 0):
                    self.assertEqual(verify(None), {"SecureBoot": 1, "SetupMode": 0})
                else:
                    with self.assertRaises(ValueError):
                        verify(None)

    def test_both_native_runner_paths_select_secure_firmware(self):
        script = (Path(__file__).resolve().parents[1] / "scripts/images/build.sh").read_text()
        for path in ("OVMF/OVMF_CODE_4M.secboot.fd", "AAVMF/AAVMF_CODE.secboot.fd"):
            self.assertIn("fw=/usr/share/" + path, script)
