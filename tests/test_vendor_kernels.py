import importlib.util
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location("vendor_records", Path(__file__).resolve().parents[1] / "scripts/vendor/records.py")
vendor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vendor)


class VendorRecords(unittest.TestCase):
    def test_openkylin_tracks_generic_release_series(self):
        names = ["linux-image-unsigned-7.0.0-6-generic", "linux-image-unsigned-6.6.0-25-generic",
                 "linux-image-unsigned-7.0.0-6-lowlatency", "linux-image-7.0.0-6-generic-dbg"]
        self.assertEqual(vendor.candidates("openkylin-3", "amd64", names), names[:1])
        self.assertEqual(vendor.candidates("openkylin-2", "arm64", names), names[1:2])

    def test_binary_mirror_locator_is_arch_version_and_digest_bound(self):
        row = ("Package: linux-image-test\nArchitecture: amd64\nVersion: 1.1-1\n"
               "Filename: pool/_new/main/l/linux/linux-image-test_1.1-1_amd64.deb\nSHA256: " + "a"*64)
        self.assertEqual(vendor.binary_location(row, 'linux-image-test', '1.1-1', 'amd64')[1], "a"*64)
        for bad in (row.replace('1.1-1', '1.0-1'), row.replace('amd64', 'arm64'), row.replace('pool/_new/', '../'),
                    row + '\n\n' + row.replace("a"*64, "b"*64)):
            with self.assertRaises(ValueError):
                vendor.binary_location(bad, 'linux-image-test', '1.1-1', 'amd64')

    def test_file_service_redirect_keeps_official_host_and_signed_filename(self):
        name = 'linux_6.6.0-27.0ok3.dsc'
        link = 'http://files.build.openkylin.top/8739745/' + name
        self.assertEqual(vendor.file_service_url(link, name), link.replace('http:', 'https:'))
        for invalid in (link + '?download=other', link.replace('files.', 'untrusted.'), link + '.other', link.replace('/8739745/', '/../../')):
            with self.assertRaises(ValueError):
                vendor.file_service_url(invalid, name)

    def test_exact_source_revision_sha_and_safe_file_names(self):
        stanza = ("Package: linux\nVersion: 7.0.0-2.0ok7\nChecksums-Sha256:\n" +
                  " " + "1" * 64 + " 200 linux_7.0.0.dsc\n " + "2" * 64 + " 500 linux_7.0.0.tar.xz\n")
        self.assertEqual(len(vendor.source_files(stanza, "linux", "7.0.0-2.0ok7")), 2)
        self.assertEqual(vendor.source_files(stanza, "linux-upstream", "7.0.0-2.0ok7"), {})
        self.assertEqual(vendor.source_files(stanza, "linux", "7.0.0-2.0ok8"), {})
        for changed in [stanza.replace(" linux_7.0.0.dsc", " ../linux_7.0.0.dsc"),
                        stanza + "\n" + stanza.replace("1" * 64, "3" * 64)]:
            with self.assertRaises(ValueError):
                vendor.source_files(changed, "linux", "7.0.0-2.0ok7")


class VendorCommands(unittest.TestCase):
    def cli(self, record, operation, *args):
        from contextlib import redirect_stdout
        import io
        import sys
        from unittest.mock import patch
        out = io.StringIO()
        with patch.object(sys, "argv", ["records.py", operation, str(record), *args]), redirect_stdout(out):
            vendor.main()
        return out.getvalue()

    def test_signed_archive_selection_and_exact_source_receipts(self):
        import hashlib
        import json
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            record = root / "record.json"
            name = "linux-image-7.0.0-amd64-desktop"
            checksum = "a" * 64
            filename = "pool/main/l/linux/linux_7.0.0_amd64.deb"
            meta = "Package: linux-image-deepin-amd64\nVersion: 1.2-1\nDepends: " + name
            binary = (f"Package: {name}\nVersion: 7.0.0-2\nArchitecture: amd64\nSource: linux (7.0.0-1)\n"
                      f"Filename: {filename}\nSHA256: {checksum}\n")
            with patch.object(vendor, "apt", side_effect=[name, meta, binary]):
                self.cli(record, "select", "deepin-25", "amd64")
            data = json.loads(record.read_text())
            self.assertEqual(("7.0.0-1", name, checksum), (data["source_version"], data["binary"], data["binary_sha256"]))
            record.write_text(json.dumps(dict(data, architecture="amd64")))
            with patch.object(vendor, "apt", return_value=binary):
                self.assertEqual(filename + "\t" + checksum, self.cli(record, "binary-location", name, "7.0.0-2").strip())
            files = {"linux_7.0.0.dsc": b"control", "linux_7.0.0.tar.xz": b"tar data"}
            sources = ("Package: linux\nVersion: 7.0.0-1\nChecksums-Sha256:\n" + "".join(
                f" {hashlib.sha256(blob).hexdigest()} {len(blob)} {file}\n" for file, blob in files.items()))
            with patch.object(vendor, "apt", return_value=sources):
                self.cli(record, "source")
            (root / "linux_7.0.0.dsc").write_bytes(files["linux_7.0.0.dsc"])
            self.cli(record, "verify", "inspect", temp)
            self.assertEqual("dsc-verified", json.loads(record.read_text())["source_status"])
            (root / "linux_7.0.0.tar.xz").write_bytes(b"changed!")
            with self.assertRaisesRegex(ValueError, "verification failed"):
                self.cli(record, "verify", "build", temp)
            (root / "linux_7.0.0.tar.xz").write_bytes(files["linux_7.0.0.tar.xz"])
            self.cli(record, "verify", "build", temp)
            self.assertEqual("all-source-files-verified", json.loads(record.read_text())["source_status"])
            with self.assertRaisesRegex(ValueError, "verification mode"):
                self.cli(record, "verify", "unknown", temp)
            record.write_text(json.dumps(dict(data, source_files={}, source_status="unresolved")))
            with self.assertRaisesRegex(ValueError, "signed source file list"):
                self.cli(record, "verify", "build", temp)
            self.assertEqual("unresolved", json.loads(record.read_text())["source_status"])

    def test_vendor_https_redirects_and_missing_or_multiple_kernel_dependencies(self):
        from unittest.mock import patch
        data = {"source_package": "linux", "source_version": "1:7.0", "source_files": {"linux.dsc": {}}}
        with patch.object(vendor.ssl, "create_default_context"), patch.object(vendor.http.client, "HTTPSConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            self.assertIn("/1%3A7.0/linux.dsc", vendor.source_url(data, "linux.dsc"))
            response.status = 302
            response.getheader.return_value = "http://files.build.openkylin.top/123/linux.dsc"
            self.assertEqual("https://files.build.openkylin.top/123/linux.dsc", vendor.source_url(data, "linux.dsc"))
            response.status = 404
            with self.assertRaisesRegex(ValueError, "HTTP 404"):
                vendor.source_url(data, "linux.dsc")
            with self.assertRaisesRegex(ValueError, "Unindexed"):
                vendor.source_url(data, "wrong.dsc")
            self.assertEqual(3, connect.return_value.close.call_count)
        with patch.object(vendor, "apt", return_value=""):
            with self.assertRaisesRegex(ValueError, "default kernel metapackage"):
                vendor.binary("deepin-25", "amd64")
            with self.assertRaisesRegex(ValueError, "No matching native"):
                vendor.binary("openkylin-3", "amd64")

    def test_broken_apt_index_never_overwrites_the_signed_source_record(self):
        import json
        import subprocess
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            record = Path(temp, "record.json")
            data = {"source_package": "linux", "source_version": "7.0.0-1", "source_status": "indexed"}
            record.write_text(json.dumps(data))
            with patch.object(vendor.subprocess, "check_output", side_effect=subprocess.CalledProcessError(100, "apt-cache")):
                with self.assertRaises(subprocess.CalledProcessError):
                    self.cli(record, "source")
            self.assertEqual(json.loads(record.read_text()), data)
            with patch.object(vendor, "apt", return_value=""):
                self.cli(record, "source")
            self.assertEqual(json.loads(record.read_text())["source_status"], "exact source absent from signed Sources")

    def test_deepin_rejects_ambiguous_meta_dependencies_and_malformed_sources(self):
        from unittest.mock import patch
        name = "linux-image-7.0.0-amd64-desktop"
        other = name + "-rolling"
        meta = f"Package: linux-image-deepin-amd64\nVersion: 1\nDepends: {name}, {other}\n"
        with patch.object(vendor, "apt", side_effect=[name + "\n" + other, meta]):
            with self.assertRaisesRegex(ValueError, "one native"):
                vendor.binary("deepin-25", "amd64")
        deb = f"Package: {name}\nVersion: 1\nArchitecture: amd64\nSHA256: " + "a"*64 + "\nSource: invalid()"
        with patch.object(vendor, "apt", side_effect=[name, meta.replace(", " + other, ""), deb]):
            with self.assertRaisesRegex(ValueError, "source identity"):
                vendor.binary("deepin-25", "amd64")
