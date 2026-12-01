import hashlib
import json
import runpy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


lab = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/lab/vendor-installed.py"))


class VendorDesktopTests(unittest.TestCase):
    def test_community_derivative_and_incomplete_version_are_rejected(self):
        for target, relative in (("uos", "deepin"), ("kylin", "openkylin")):
            self.assertEqual(lab["desktop_identity"](f'ID={target}\nVERSION_ID="25"\n', target)["VERSION_ID"], "25")
            for content in (f"ID={relative}\nVERSION_ID=25", f"ID={target}", f"ID={target}\nID={target}"):
                with self.assertRaises(ValueError):
                    lab["desktop_identity"](content, target)

    def test_revision_architecture_and_payload_are_bound_to_the_signed_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = dict(version="7.3.7", arch="amd64", profile="generic", kernelrelease="7.3-test", deb_version="7.3.7-2")
            record = root / "build-info-amd64.json"
            record.write_text(json.dumps(info))
            image = root / "linux-image-7.3-test_7.3.7-2_amd64.deb"
            image.write_bytes(b"fixture")
            sums = {record.name: lab["digest"](record), image.name: lab["digest"](image),
                    "linux-xxtxtop-desktop_7.3.7-4_amd64.deb": "0" * 64}
            self.assertEqual(lab["signed_identity"](root, "kernel-v7.3.7-r4", "amd64", sums), (info, image))
            for tag, arch in (("kernel-v7.3.7-r3", "amd64"), ("bad", "amd64"), ("kernel-v7.3.7-r4", "i386")):
                with self.assertRaises(ValueError):
                    lab["signed_identity"](root, tag, arch, sums)
            image.write_bytes(b"different")
            with self.assertRaises(ValueError):
                lab["signed_identity"](root, "kernel-v7.3.7-r4", "amd64", sums)

    @unittest.skipUnless(shutil.which("dpkg-deb"), "Debian package tools required")
    def test_installed_boot_bytes_must_equal_the_actual_deb_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "package"
            (src / "DEBIAN").mkdir(parents=True)
            (src / "boot").mkdir()
            (src / "DEBIAN/control").write_text(
                "Package: linux-image-fixture\nVersion: 1\nArchitecture: all\nMaintainer: Test <test@example.invalid>\nDescription: test\n")
            image = src / "boot/vmlinuz-7.3-fixture"
            image.write_bytes(b"kernel fixture")
            deb = root / "test.deb"
            subprocess.run(["dpkg-deb", "--build", src, deb], check=True)
            self.assertEqual(lab["installed_image"](deb, "7.3-fixture", image), hashlib.sha256(image.read_bytes()).hexdigest())
            image.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                lab["installed_image"](deb, "7.3-fixture", image)
