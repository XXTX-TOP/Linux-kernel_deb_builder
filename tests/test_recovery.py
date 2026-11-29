import hashlib
import io
from pathlib import Path
import runpy
import tarfile
import tempfile
import unittest
import zipfile

RECOVER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/recover-archive.py"))


class RecoveryTests(unittest.TestCase):
    def test_only_complete_checked_bundles_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pkg = folder / "image.deb"
            pkg.write_bytes(b"example")
            (folder / "SHA256SUMS").write_text(f"{hashlib.sha256(b'example').hexdigest()}  ./image.deb\n")
            self.assertEqual(RECOVER["verify_bundle"](folder), folder)
            pkg.unlink()
            with self.assertRaises(FileNotFoundError):
                RECOVER["verify_bundle"](folder)
            pkg.write_bytes(b"example")
            (folder / "extra.deb").touch()
            with self.assertRaisesRegex(ValueError, "Unlisted"):
                RECOVER["verify_bundle"](folder)
            pkg.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                RECOVER["verify_bundle"](folder)

    def test_legacy_changes_covers_all_binary_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            content = b"completed-deb"
            (root / "image.deb").write_bytes(content)
            changes = root / "kernel.changes"
            changes.write_text(
                "Format: 1.8\nArchitecture: arm64\nVersion: 7.3.6-1068\nChecksums-Sha256:\n"
                f" {hashlib.sha256(content).hexdigest()} {len(content)} image.deb\n"
            )
            verify = RECOVER["verify_legacy_debs"]
            self.assertEqual(verify(root, "7.3.6-1068", "arm64"), root)
            with self.assertRaisesRegex(ValueError, "differs"):
                verify(root, "7.3.6-9", "arm64")
            (root / "extra.deb").touch()
            with self.assertRaisesRegex(ValueError, "cover all"):
                verify(root, "7.3.6-1068", "arm64")

    def test_zip_path_must_stay_relative(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "data.zip"
            with zipfile.ZipFile(file, "w") as archive:
                archive.writestr("../outside", "wrong")
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                RECOVER["unpack_zip"](file, Path(tmp) / "dest")

    @unittest.skipUnless(hasattr(tarfile, "data_filter"), "staging uses Ubuntu 24.04 Python tar filters")
    def test_header_symlink_survives_without_following_it(self):
        release = "7.3.6-arm64"
        path = f"debian/linux-headers-{release}/lib/modules/{release}"
        with tempfile.TemporaryDirectory() as tmp:
            blob = io.BytesIO()
            with tarfile.open(fileobj=blob, mode="w") as archive:
                directory = tarfile.TarInfo(path)
                directory.type = tarfile.DIRTYPE
                archive.addfile(directory)
                link = tarfile.TarInfo(path + "/build")
                link.type = tarfile.SYMTYPE
                link.linkname = "/usr/src/linux-headers-" + release
                archive.addfile(link)
            blob.seek(0)
            root = Path(tmp) / "staging"
            RECOVER["unpack_staging"](root, blob)
            self.assertEqual((root / path / "build").readlink(), Path(link.linkname))
