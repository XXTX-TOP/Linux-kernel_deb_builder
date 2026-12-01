import json
import platform
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HW = runpy.run_path(str(ROOT / 'scripts/hardware-report.py'))


class HardwareReportTests(unittest.TestCase):
    def test_allowlisted_cpu_board_and_driver_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, value in {
                'proc/cpuinfo': 'processor: 0\nmodel name: Model X\nSerial: secrethere\n',
                'proc/uptime': '123.45 26.78', 'sys/devices/system/cpu/online': '0-3,8-9',
                'sys/class/dmi/id/product_name': 'Test workstation',
                'sys/class/dmi/id/board_name': 'Node 10.1.2.3', 'sys/class/dmi/id/product_serial': 'secrethere',
                'sys/firmware/devicetree/base/model': 'Board AA:BC:CD:DE:EF:F0',
            }.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value)
            for slot in ('0000:ab:10.1', '0000:bb:13.2'):
                d = root / 'sys/bus/pci/devices' / slot
                d.mkdir(parents=True)
                (d / 'driver').symlink_to('/sys/bus/pci/drivers/fixture')
            collect = HW['collect']
            r = collect(root, 'aarch64', '7.3.6-arm64-xxtxtop', 'none', False)
            self.assertEqual((r['environment'], r['cpu']['online'], r['boot']['uptime_seconds']), ('unconfirmed', 6, 123))
            self.assertEqual(r['bound_drivers'], {'pci': ['fixture']})
            self.assertIsNone(r['board']['device_tree_model'])
            self.assertIsNone(r['board']['board_name'])
            rendered = json.dumps(r)
            for sensitive in ('secrethere', '0000:ab', 'AA:BC', '10.1.2.3'):
                self.assertNotIn(sensitive, rendered)
            self.assertEqual(collect(root, 'aarch64', '7.3.6', None, True)['environment'], 'physical_self_reported')
            with self.assertRaisesRegex(ValueError, 'running kernel'):
                collect(root, 'aarch64', '7.3.6', None, False, '7.3.5')
            for known in ('kvm', 'docker'):
                with self.assertRaisesRegex(ValueError, 'Virtualization'):
                    collect(root, 'aarch64', '7.3.6', known, True)
            (root / '.dockerenv').touch()
            self.assertEqual(collect(root, 'aarch64', '7.3.6', None, False)['environment'], 'virtualized')
            with self.assertRaisesRegex(ValueError, 'Virtualization'):
                collect(root, 'aarch64', '7.3.6', None, True)

    @unittest.skipUnless(platform.system() == 'Linux', 'requires a running Linux kernel')
    def test_observe_actual_linux_without_hardware_attestation(self):
        report = HW['collect'](Path('/'), platform.machine(), platform.release(), HW['detect_systemd'](), False)
        self.assertEqual(report['kernel_release'], HW['description'](platform.release()))
        self.assertNotEqual(report['environment'], 'physical_self_reported')
        self.assertTrue(report['boot']['running_kernel_observed'])
        self.assertIsInstance(report['cpu']['online'], int)

    def test_physical_receipt_cli_requires_linux_target_and_expected_kernel(self):
        from contextlib import redirect_stderr, redirect_stdout
        import io
        import pathlib
        import subprocess
        import sys
        from unittest.mock import patch

        script = ROOT / "scripts/hardware-report.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "proc").mkdir()
            (root / "proc/cpuinfo").write_text("processor: 0\nmodel name: Fixture CPU\n")
            (root / "usr/bin").mkdir(parents=True)
            (root / "usr/bin/systemd-detect-virt").touch()
            def path(name):
                if str(name).startswith("/"):
                    return root / str(name).lstrip("/")
                return Path(name)
            with patch.object(pathlib, "Path", side_effect=path), patch.object(platform, "system", return_value="Linux"), \
                    patch.object(platform, "release", return_value="7.3.7-fixture"), patch.object(platform, "machine", return_value="aarch64"), \
                    patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "none\n")) as detect:
                args = [str(script), "--expected-kernel", "7.3.7-fixture", "--attest-physical"]
                with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as out:
                    runpy.run_path(str(script), run_name="__main__")
                    report = json.loads(out.getvalue())
                self.assertEqual(("physical_self_reported", "7.3.7-fixture", "aarch64"),
                                 (report["environment"], report["kernel_release"], report["architecture"]))
                detect.return_value = subprocess.CompletedProcess([], 0, "kvm\n")
                with patch.object(sys, "argv", args), redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                    runpy.run_path(str(script), run_name="__main__")
                self.assertIn("Virtualization was detected", err.getvalue())
                with patch.object(sys, "argv", [str(script), "--attest-physical"]), redirect_stderr(io.StringIO()) as err, \
                        self.assertRaises(SystemExit):
                    runpy.run_path(str(script), run_name="__main__")
                self.assertIn("requires --expected-kernel", err.getvalue())
