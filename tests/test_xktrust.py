import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("trust_release", ROOT / "scripts/trust/release.py")
trust = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trust)


class ReleaseInventory(unittest.TestCase):
    def test_signed_manifest_rejects_ambiguous_and_unsafe_names(self):
        digest = "a" * 64
        for names in (["../bad"], ["bad name"], ["a", "a"], ["/absolute"], []):
            with self.subTest(names=names), self.assertRaises(ValueError):
                trust.signed_manifest("\n".join(f"{digest}  {name}" for name in names))
        self.assertEqual(trust.signed_manifest(f"{digest} *linux.deb"), {"linux.deb": digest})

    def test_plain_digest_success_cannot_replace_an_embedded_rpm_signature(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "assets"
            root.mkdir()
            with (
                patch.object(trust.subprocess, "run"),
                patch.object(trust.subprocess, "check_output", return_value="Payload SHA256 digest: OK"),
            ):
                with self.assertRaisesRegex(ValueError, "embedded RPM"):
                    trust.native_signatures(root, {"image.rpm": "a" * 64})
            with self.assertRaisesRegex(ValueError, "Pacman"):
                trust.native_signatures(root, {"image.pkg.tar.zst": "b" * 64})

    def test_firmware_and_resolved_packages_bind_to_both_inventory_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            name = "arm.img"
            (root / name).write_bytes(b"firmware")
            digest = trust.sha(root / name)
            firmware = {
                "files": [{"name": name, "bytes": 8, "sha256": digest}],
                "target": "armsr/armv8",
                "version": "25.12.6",
            }
            (root / "firmware.json").write_text(json.dumps(firmware))
            (root / "resolved-packages.txt").write_text("busybox - 1.37.0-r1\n")
            entries = trust.inventory(root, {name: digest}, "openwrt-v25.12.6-r1")
            records = trust.bom_records(entries, root, "https://example.org/")
            release = {"published_at": "2026-11-29T14:00:00Z", "html_url": "https://example.org/tag"}
            spdx, cdx = trust.bills("test", release, records)
            self.assertEqual(spdx["packages"][0]["checksums"][0]["checksumValue"], digest)
            self.assertEqual(cdx["components"][0]["hashes"][0]["content"], digest)
            self.assertEqual(cdx["components"][1]["version"], "1.37.0-r1")
            self.assertEqual(cdx["components"][1]["name"], "busybox")
            with self.assertRaisesRegex(ValueError, "disagrees"):
                trust.inventory(root, {name: "0" * 64}, "openwrt-v25.12.6-r1")

    def test_signed_feed_reports_package_version_and_arch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, fmt, arch in (
                ("xxtx-platform_1.0-r2_x86_64.ipk", "ipk", "x86_64"),
                ("xxtx-platform-1.0-r2.apk", "apk", "x86/64"),
            ):
                (root / "feed.json").write_text(
                    json.dumps({"target": "x86/64", "format": fmt, "input_packages": [{"name": name}]})
                )
                (entry,) = trust.inventory(root, {name: "a" * 64}, "openwrt-feed-v24.10.8-r1")
                self.assertEqual(
                    (entry["name"], entry["version"], entry["arch"]), ("xxtx-platform", "1.0-r2", arch)
                )
