import csv
import gzip
import hashlib
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LegacyTests(unittest.TestCase):
    def test_archives_are_inert_and_match_the_recorded_source(self):
        folder = ROOT / "legacy" / "history"
        with (folder / "manifest.tsv").open() as stream:
            entries = list(csv.DictReader(stream, delimiter="\t"))
        self.assertTrue(any(row["old_path"] == "install_kernel" for row in entries))
        for row in entries:
            with self.subTest(file=row["old_path"]):
                archive = folder / row["archive"]
                self.assertFalse(archive.stat().st_mode & 0o111)
                content = archive.read_bytes()
                if row["archive"].endswith(".elf.gz"):
                    original = gzip.decompress(content)
                    self.assertTrue(original.startswith(b"\x7fELF"))
                elif row["old_path"].endswith((".py", ".cpp", ".sh")):
                    lines = content.splitlines(keepends=True)
                    self.assertTrue(all(line.startswith(b"# ") for line in lines))
                    original = b"".join(line[2:] for line in lines)
                else:
                    original = content
                self.assertEqual(len(original), int(row["bytes"]))
                self.assertEqual(hashlib.sha256(original).hexdigest(), row["sha256"])

    def test_old_installer_default_is_read_only_help(self):
        proc = subprocess.run([str(ROOT / "install_kernel")], capture_output=True, text=True, check=True)
        self.assertIn("xkernel list", proc.stdout)
