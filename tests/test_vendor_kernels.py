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
