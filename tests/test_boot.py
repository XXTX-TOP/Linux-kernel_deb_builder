"""Exercise the smoke-test command line and its completed guest-log checks."""
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest


BOOT = Path(__file__).resolve().parents[1] / "scripts/boot-test.sh"
RELEASE = "7.3.6-arm64-xxtxtop"


class BootTests(unittest.TestCase):
    def run_guest(self, guest):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "package.deb"
            # The mock dpkg extractor emits a real filesystem tar stream.
            with tarfile.open(package, "w") as archive:
                image = tarfile.TarInfo(f"./boot/vmlinuz-{RELEASE}")
                image.size = 6
                archive.addfile(image, io.BytesIO(b"kernel"))
            commands = {
                "realpath": 'if [ "$1" = -m ]; then shift; fi; echo "$1"',
                "dpkg-deb": 'if [ "$1" = -f ]; then echo arm64; else cat "$2"; fi',
                "cc": "touch init",
                "fakeroot": "echo initramfs",
                "timeout": 'shift 2; exec "$@"',
                "qemu-system-aarch64": '''
case " $* " in
    *" -nic none "*) ;;
    *) echo 'failed to find romfile "efi-virtio.rom"' >&2; exit 1 ;;
esac
''' + guest,
            }
            for name, body in commands.items():
                tool = root / name
                tool.write_text("#!/bin/sh\n" + body + "\n")
                tool.chmod(0o755)
            log = root / "boot.log"
            run = subprocess.run(
                ["bash", str(BOOT), str(package), RELEASE, str(log)],
                env={**os.environ, "PATH": str(root) + ":" + os.environ["PATH"]},
                capture_output=True, text=True,
            )
            return run, log.read_text()

    def test_arm_boot_needs_no_optional_network_firmware(self):
        marker = f"XXTX_BOOT_OK {RELEASE} aarch64"
        run, log = self.run_guest(f"printf '{marker}\\r\\n'")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(marker, run.stdout)
        self.assertIn(marker, log)

    def test_qemu_error_is_visible_and_preserves_status(self):
        run, log = self.run_guest("echo firmware unavailable >&2; exit 17")
        self.assertEqual(run.returncode, 17)
        self.assertIn("firmware unavailable", run.stderr)
        self.assertIn("firmware unavailable", log)

    def test_wrong_release_is_reported_even_when_qemu_exits_successfully(self):
        run, _ = self.run_guest("echo 'XXTX_BOOT_OK wrong-version aarch64'")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("wrong-version", run.stderr)
        self.assertIn(RELEASE, run.stderr)
