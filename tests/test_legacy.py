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

    def test_desktop_viewer_shows_snapshots_and_actual_host_release_without_modifying_files(self):
        import runpy
        import sys
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        path = ROOT / "legacy/version_viewer.py"
        read = runpy.run_path(str(path))["read_snapshots"]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "stable.txt").write_text("7.3.7\n")
            (folder / "longterm.txt").write_text("\n")
            self.assertEqual([("stable", "7.3.7"), ("mainline", "无记录"), ("longterm", "无记录")], read(folder))
        window, label = Mock(), Mock()
        toolkit = SimpleNamespace(Tk=lambda:window, ttk=SimpleNamespace(Frame=Mock(), Label=label))
        with patch.dict(sys.modules, tkinter=toolkit), patch("platform.release", return_value="fixture-kernel"):
            runpy.run_path(str(path), run_name="__main__")
        labels = [call.kwargs["text"] for call in label.call_args_list]
        self.assertEqual(["stable", "mainline", "longterm", "本机内核"], labels[::2])
        self.assertEqual("fixture-kernel", labels[-1])
        window.mainloop.assert_called_once_with()
