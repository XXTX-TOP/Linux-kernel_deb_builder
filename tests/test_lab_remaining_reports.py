import contextlib
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

LAB = Path(__file__).resolve().parents[1] / 'scripts/lab'


class LabReportEntrypoints(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        self.out = self.root / 'out'
        self.out.mkdir()

    def cli(self, filename, args, env):
        script = LAB / filename
        with patch.object(sys, 'argv', [str(script), *map(str, args)]), patch.dict(os.environ, env), contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(script), run_name='__main__')

    def test_live_project_requires_matching_boot_even_after_successful_host_step(self):
        (self.root / 'bundle').mkdir()
        (self.root / 'bundle/build-info.json').write_text('{"version":"7.3.7","kernelrelease":"7.3.7-x","profile":"generic"}')
        log = 'XXTX_LIVE deepin 25.1 7.3.7-x disk\nXXTX_LIVE_END 7.3.7-x\nXXTX_UEFI_LIVE 7.3.7-x\nXXTX_DESKTOP wayland user\n'
        for text, expected in ((log, 'PASS'), (log.replace('7.3.7-x', 'vendor'), 'ERROR')):
            (self.out / 'boot.log').write_text(text)
            with self.assertRaises(SystemExit) as exit_code:
                self.cli('distro-vm-report.py', [self.out], {'MODE': 'project', 'DISTRO': 'deepin-25', 'OUTCOME': 'success', 'SECONDS_USED': '12'})
            report = json.loads((self.out / 'report.json').read_text())
            self.assertEqual(exit_code.exception.code == 0, expected == 'PASS')
            self.assertEqual(report['tests'][0]['status'], expected)
            self.assertEqual(report['tests'][0]['seconds'], 12)
            self.assertEqual(report['version'], '7.3.7')

    def test_normal_guest_receipts_and_tampered_input_produce_distinct_saved_reports(self):
        info = {'arch': 'amd64', 'kernelrelease': '7.3.7-x', 'version': '7.3.7', 'profile': 'generic'}
        (self.root / 'bundle').mkdir()
        (self.root / 'bundle/build-info.json').write_text(json.dumps(info))
        guest = runpy.run_path(str(LAB / 'report.py'))['GUEST']
        rows = ['XXTX_LAB_ID 7.3.7-x x86_64', *['XXTX_LAB_TEST\t' + name + '\tPASS\t4\tobserved' for name in guest], 'XXTX_LAB_END 7.3.7-x x86_64']
        for extra, level, expect in (([], 'L3', 0), ([rows[1]], 'L4', 1)):
            (self.out / 'guest.log').write_text('\n'.join(rows + extra))
            with self.assertRaises(SystemExit) as code:
                self.cli('report.py', ['kernel-selftest', self.out, 'success'], {'ARCH': 'amd64', 'LEVEL': level, 'PROFILE': 'minimal'})
            self.assertEqual(code.exception.code, expect)
            data = json.loads((self.out / 'report.json').read_text())
            self.assertEqual(data['profile'], 'generic')
            self.assertEqual(data['version'], '7.3.7')
            if extra:
                self.assertEqual(data['tests'][0]['name'], 'result-integrity')
                self.assertEqual(data['tests'][0]['status'], 'ERROR')

    def test_installed_report_preserves_missing_rollback_as_error(self):
        (self.out / 'base.log').write_text('XXTX_INSTALLED base deepin 25.1 7.1\n')
        (self.out / 'updated.log').write_text('XXTX_INSTALLED updated deepin 25.1 7.2\nXXTX_PHASE_DONE updated deepin\n')
        (self.out / 'base-seconds.txt').write_text('14')
        self.cli('installed-report.py', ['deepin-25', self.out], {})
        tests = json.loads((self.out / 'report.json').read_text())['tests']
        self.assertEqual([t['status'] for t in tests], ['PASS', 'PASS', 'ERROR', 'SKIP'])
        self.assertEqual(tests[0]['seconds'], 14)
        self.assertIsNone(tests[2]['seconds'])

    def test_initramfs_main_stream_after_padding_is_located_by_cli(self):
        archive = self.root / 'initrd'
        archive.write_bytes(b'\0' * 512 + b'\x28\xb5\x2f\xfd')
        script = LAB / 'initrd-stream.py'
        with patch.object(sys, 'argv', [str(script), str(archive)]), contextlib.redirect_stdout(io.StringIO()) as log:
            runpy.run_path(str(script), run_name='__main__')
        self.assertEqual(log.getvalue().strip(), '512 zstd')
