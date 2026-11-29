import runpy
import unittest
from pathlib import Path

ABI = runpy.run_path(str(Path(__file__).resolve().parents[1] / "openwrt/full_abi.py"))
UPSTREAM = {"version": "6.12.112", "release": "1", "vermagic": "a" * 32}
CUSTOM = {"version": "6.12.112", "release": "1", "vermagic": "b" * 32}


class FullFirmwareABI(unittest.TestCase):
    def test_kernel_and_installed_modules_must_agree(self):
        version = "6.12.112~" + CUSTOM["vermagic"] + "-r1"
        contents = (
            f"P:kernel\nV:{version}\nA:x86_64\n\nP:kmod-test\nV:6.12.112-r1\nA:x86_64\nD:kernel={version}\n"
        )
        evidence, manifest = ABI["package_evidence"]("apk", contents, CUSTOM, "x86_64")
        self.assertEqual(evidence["bound_modules"], 1)
        self.assertIn("kernel - " + version, manifest)
        with self.assertRaisesRegex(ValueError, "source ABI"):
            ABI["package_evidence"]("apk", contents, UPSTREAM, "x86_64")
        with self.assertRaisesRegex(ValueError, "Foreign kernel"):
            ABI["package_evidence"](
                "apk", contents.replace("D:kernel=" + version, "D:kernel=foreign-r1"), CUSTOM, "x86_64"
            )
        with self.assertRaisesRegex(ValueError, "architecture"):
            ABI["package_evidence"]("apk", contents, CUSTOM, "aarch64_generic")
