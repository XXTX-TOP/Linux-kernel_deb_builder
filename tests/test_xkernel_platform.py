import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("xkernel_platform", str(ROOT/"packaging/xkernel/xkernel"))
spec = importlib.util.spec_from_loader(loader.name, loader)
xkernel = importlib.util.module_from_spec(spec)
loader.exec_module(xkernel)


class PlatformTests(unittest.TestCase):
    def test_distro_identity_and_readonly_submount(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"etc").mkdir()
            (root/"proc/self").mkdir(parents=True)
            mount = root/"proc/self/mountinfo"
            mount.write_text("10 0 8:1 / / rw,relatime - ext4 /dev/vda1 rw\n")
            (root/"etc/os-release").write_text('ID=debian\nVERSION_ID="13"\n')
            self.assertEqual(xkernel.platform_info(root)["adapter"], "apt-grub")
            for name in ("deepin","openKylin","uos","kylin"):
                (root/"etc/os-release").write_text("ID="+name+"\n")
                self.assertEqual(xkernel.platform_info(root)["adapter"], "inspect-only")
            (root/"etc/os-release").write_text("ID=ubuntu\n")
            mount.write_text(mount.read_text()+"11 10 8:2 / /boot ro - ext4 /dev/vda2 rw\n")
            self.assertIn("Read-only filesystem for /boot", xkernel.platform_info(root)["reasons"])

    def test_reject_each_write_before_any_package_or_boot_command(self):
        with patch.object(xkernel, "platform_info", return_value={"reasons":["immutable"]}):
            for command in ("install","upgrade","rollback","clean"):
                with self.assertRaises(xkernel.Refused):
                    xkernel.check_platform(command, True)
            for command in ("platform","status","rollback","clean"):
                self.assertTrue(xkernel.check_platform(command)["reasons"])
