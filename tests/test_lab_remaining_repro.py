import contextlib
import hashlib
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

LAB = Path(__file__).resolve().parents[1] / 'scripts/lab'


class ReproducibilityInputs(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ar') and shutil.which('dpkg-deb'), 'requires Debian archive tools')
    def test_manifest_covers_control_payload_links_modes_and_container_bytes(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            package = root / 'pkg'
            (package / 'DEBIAN').mkdir(parents=True)
            (package / 'DEBIAN/control').write_text('Package: lab-test\nVersion: 1\nArchitecture: all\nMaintainer: Test <test@example.org>\nDescription: fixture\n')
            (package / 'value').write_bytes(b'payload')
            (package / 'value').chmod(0o640)
            (package / 'link').symlink_to('value')
            deb = root / 'sample.deb'
            subprocess.run(['dpkg-deb', '--build', '--root-owner-group', str(package), str(deb)], check=True, capture_output=True)
            (root / 'build-info.json').write_text('{}')
            (root / 'kernel.config').write_text('CONFIG_TMPFS=y\n')
            out = root / 'manifest.json'
            script = LAB / 'reproducibility.py'
            with patch.object(sys, 'argv', [str(script), 'manifest', str(root), str(out)]):
                runpy.run_path(str(script), run_name='__main__')
            entries = json.loads(out.read_text())
            payload = entries['sample.deb/--fsys-tarfile/./value']
            self.assertEqual(payload[2], 0o640)
            self.assertEqual(payload[-1], hashlib.sha256(b'payload').hexdigest())
            self.assertEqual(entries['sample.deb/--fsys-tarfile/./link'][8], 'value')
            self.assertIn('sample.deb/--ctrl-tarfile/./control', entries)
            self.assertEqual(entries['sample.deb'], hashlib.sha256(deb.read_bytes()).hexdigest())
            self.assertTrue(any(key.startswith('sample.deb/ar/data.tar.') for key in entries))

    def test_no_package_cannot_be_reported_as_reproducible(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / 'build-info.json').write_text('{}')
            tool = runpy.run_path(str(LAB / 'reproducibility.py'))
            with self.assertRaisesRegex(ValueError, 'No Debian packages'):
                tool['manifest'](root)


class LabBinaryCollection(unittest.TestCase):
    def test_resolved_libraries_are_copied_and_missing_dependencies_are_rejected(self):
        script = LAB / 'copy-binary.py'
        with tempfile.TemporaryDirectory() as name:
            tmp = Path(name)
            image = tmp / 'initramfs'
            (image / 'tools').mkdir(parents=True)
            binary = tmp / 'program'
            binary.write_bytes(b'ELF stub')
            lib = tmp / 'libfixture.so.1'
            lib.write_bytes(b'library')
            args = [str(script), str(image), str(binary), 'probe']
            with patch.object(sys, 'argv', args):
                good = subprocess.CompletedProcess([], 0, f'libfixture.so.1 => {lib} (0xf00)\n', '')
                with patch('subprocess.run', return_value=good):
                    runpy.run_path(str(script), run_name='__main__')
                self.assertEqual((image / lib.relative_to('/')).read_bytes(), lib.read_bytes())
                self.assertEqual((image / 'tools/probe').read_bytes(), binary.read_bytes())
                for status, stdout, stderr, expected in (
                    (1, '', 'not a dynamic executable', None),
                    (1, '', 'bad ELF', 'ldd failed'),
                    (0, 'libother => not found', '', 'Missing library'),
                ):
                    with self.subTest(stderr=stderr), patch('subprocess.run', return_value=subprocess.CompletedProcess([], status, stdout, stderr)):
                        assertion = self.assertRaisesRegex(SystemExit, expected) if expected else contextlib.nullcontext()
                        with assertion:
                            runpy.run_path(str(script), run_name='__main__')
