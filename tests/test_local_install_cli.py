"""Check the legacy package pair CLI without changing the host package database."""
import contextlib
import io
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CLI = Path(__file__).resolve().parents[1] / "installandremove.py"


class LocalPackageCommands(unittest.TestCase):
    def invoke(self, *args):
        with patch.object(sys, "argv", [str(CLI), *map(str, args)]), self.assertRaises(SystemExit) as result:
            runpy.run_path(str(CLI), run_name="__main__")
        return result.exception.code

    def test_purge_keeps_running_release_and_never_converts_names_to_shell_commands(self):
        image, hdr = "linux-image-7.3.7-amd64", "linux-headers-7.3.7-amd64"
        with patch("platform.release", return_value="7.3.7-amd64"), patch.object(subprocess, "call") as apt:
            with contextlib.redirect_stderr(io.StringIO()) as message:
                self.assertEqual(2, self.invoke("purge", image, hdr))
                self.assertIn("running kernel", message.getvalue())
            apt.assert_not_called()
        with patch("platform.release", return_value="7.3.8-amd64"), patch("os.geteuid", return_value=1000), \
                patch.object(subprocess, "call", return_value=100) as apt:
            self.assertEqual(100, self.invoke("purge", image, hdr))
            apt.assert_called_once_with(["sudo", "--", "apt", "purge", "--", image, hdr])

    @unittest.skipUnless(shutil.which("dpkg-deb") and shutil.which("dpkg"), "Requires native Debian packaging tools")
    def test_install_inspects_real_deb_control_data_before_invoking_apt(self):
        native = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            def package(kind, revision, arch):
                stage = root / kind
                control = stage / "DEBIAN/control"
                control.parent.mkdir(parents=True, exist_ok=True)
                control.write_text(f"Package: linux-{kind}-7.3.7-test\nVersion: {revision}\nArchitecture: {arch}\n"
                                   "Maintainer: Test <test@example.org>\nDescription: Local metadata fixture\n")
                dest = root / (kind + ".deb")
                subprocess.run(["dpkg-deb", "--build", str(stage), str(dest)], check=True, stdout=subprocess.DEVNULL)
                return dest
            image = package("image", "7.3.7-2", native)
            headers = package("headers", "7.3.7-2", native)
            with patch("os.geteuid", return_value=0), patch.object(subprocess, "call", return_value=0) as apt:
                self.assertEqual(0, self.invoke("install", image, headers))
                apt.assert_called_once_with(["apt", "install", "--", str(image), str(headers)])
            for revision, arch, why in (("7.3.7-1", native, "versions differ"),
                                        ("7.3.7-2", "arm64" if native == "amd64" else "amd64", "architecture")):
                headers = package("headers", revision, arch)
                with patch.object(subprocess, "call") as apt, contextlib.redirect_stderr(io.StringIO()) as message:
                    self.assertEqual(2, self.invoke("install", image, headers))
                    self.assertIn(why, message.getvalue())
                    apt.assert_not_called()
