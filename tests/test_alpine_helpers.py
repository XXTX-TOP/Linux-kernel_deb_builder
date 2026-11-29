import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/ecosystems/musl-helpers.py"))


def elf(kind, machine=62):
    head = b"\x7fELF\x02\x01" + b"\0" * 10
    return head + kind.to_bytes(2, "little") + machine.to_bytes(2, "little") + b"\0" * 24


class MuslHeaders(unittest.TestCase):
    def test_replaces_native_host_programs_and_keeps_objects_and_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            headers = Path(directory) / "headers"
            build = Path(directory) / "build"
            headers.mkdir()
            build.mkdir()
            (headers / "fixdep").write_bytes(elf(3) + b"old")
            (build / "fixdep").write_bytes(elf(3) + b"musl")
            (headers / "module.o").write_bytes(elf(1))
            (headers / "header.h").write_text("/* header */")
            with patch("subprocess.check_output", side_effect=["/lib/ld-musl-x86_64.so.1", ""]):
                MODULE["replace"](headers, build)
            self.assertEqual((headers / "fixdep").read_bytes(), (build / "fixdep").read_bytes())
            self.assertEqual((headers / "module.o").read_bytes(), elf(1))

    def test_rejects_missing_or_glibc_helper(self):
        with tempfile.TemporaryDirectory() as directory:
            headers = Path(directory) / "headers"
            build = Path(directory) / "build"
            headers.mkdir()
            build.mkdir()
            (headers / "modpost").write_bytes(elf(3))
            with self.assertRaisesRegex(ValueError, "Missing native"):
                MODULE["replace"](headers, build)
            (build / "modpost").write_bytes(elf(3))
            with patch("subprocess.check_output", side_effect=["/lib64/ld-linux-x86-64.so.2", "libc.so.6"]):
                with self.assertRaisesRegex(ValueError, "musl"):
                    MODULE["replace"](headers, build)
