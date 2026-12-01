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

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'


def invoke(script, *args):
    with patch.object(sys, 'argv', [str(script), *map(str, args)]), contextlib.redirect_stdout(io.StringIO()) as out:
        runpy.run_path(str(script), run_name='__main__')
    return out.getvalue()


class NativeVariantEntrypoints(unittest.TestCase):
    def test_catalog_and_checked_abi_agree_for_a_native_distributed_kernel(self):
        distro = SCRIPTS / 'distro-target.py'
        catalog = json.loads(invoke(distro, 'list'))
        self.assertEqual(invoke(distro, 'field', 'openkylin-2', 'target_release').strip(), catalog['openkylin-2']['target_release'])
        self.assertEqual(invoke(distro, 'image', 'openkylin-2', 'arm64').strip(), catalog['openkylin-2']['images']['arm64'])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            invoke(distro, 'image', 'deepin-23', 'arm64')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            variant = SCRIPTS / 'native-variant.py'
            args = ('arm64', 'openkylin-2', 'phytium')
            selected = json.loads(invoke(variant, *args))
            local = '-arm64-xxtxtop-generic' + selected['suffix']
            (root / 'kernel.config').write_text(f'CONFIG_LOCALVERSION="{local}"\n')
            (root / 'build-info.json').write_text(json.dumps({'kernelrelease': '7.3.7' + local}))
            self.assertEqual(json.loads(invoke(variant, *args, '--check-bundle', root)), selected)
            (root / 'build-info.json').write_text('{"kernelrelease":"7.3.7-amd64"}')
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                invoke(variant, *args, '--check-bundle', root)

    def test_boot_critical_modules_cannot_be_reported_as_builtin(self):
        script = SCRIPTS / 'audit-kconfig.py'
        audit = runpy.run_path(str(script))
        required = (*audit['BOOT'], *audit['ARCH_BOOT']['arm64'], *audit['VM'], 'PCI_HOST_GENERIC', 'VIRTIO_MMIO')
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            config, report = root / '.config', root / 'features.tsv'
            config.write_text(''.join(f'CONFIG_{symbol}=y\n' for symbol in required))
            invoke(script, 'arm64', 'minimal', config, report)
            self.assertIn('CONFIG_VIRTIO_MMIO\ty\ty', report.read_text())
            config.write_text(config.read_text().replace('CONFIG_VIRTIO_MMIO=y', 'CONFIG_VIRTIO_MMIO=m'))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as code:
                invoke(script, 'arm64', 'minimal', config, report)
            self.assertEqual(code.exception.code, 1)
            self.assertIn('CONFIG_VIRTIO_MMIO\tm\ty', report.read_text())

    def test_static_download_entry_creates_nested_output_from_paginated_public_data(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            tag = 'kernel-v7.3.7-r1'
            pkg = 'linux-image-x_7.3.7-1_arm64.deb'
            asset_url = f'https://github.com/o/r/releases/download/{tag}/{pkg}'
            asset = {'name': pkg, 'state': 'uploaded', 'size': 3000, 'browser_download_url': asset_url}
            record = {'tag_name': tag, 'draft': False, 'prerelease': False, 'published_at': '2026-12-01T12:00:00Z', 'assets': [asset]}
            source = root / 'releases.json'
            source.write_text(json.dumps([[], [record]]))
            out = root / 'public/index.html'
            invoke(SCRIPTS / 'render-downloads.py', '--repository', 'o/r', '--releases', source, '--latest-tag', tag, '--output', out)
            self.assertIn(asset_url, out.read_text())
            source.write_text(json.dumps([[dict(record, draft=True)]]))
            invoke(SCRIPTS / 'render-downloads.py', '--repository', 'o/r', '--releases', source, '--output', out)
            self.assertNotIn(asset_url, out.read_text())

    def test_diagnostic_summary_preserves_failure_even_when_individual_kunit_case_passed(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            out = root / 'lab-output'
            out.mkdir()
            (root / 'scripts').symlink_to(SCRIPTS, target_is_directory=True)
            case = {'name': 'case', 'status': 'PASS'}
            (out / 'kunit.json').write_text(json.dumps({'name': 'group', 'test_cases': [case], 'sub_groups': []}))
            previous = Path.cwd()
            try:
                os.chdir(root)
                with patch.dict(os.environ, ELAPSED='9', VERSION='7.3.7'):
                    invoke(SCRIPTS / 'diagnostics/report.py', 'gcov', 'failure')
            finally:
                os.chdir(previous)
            record = json.loads((out / 'report.json').read_text())
            self.assertEqual([r['status'] for r in record['tests']], ['ERROR', 'PASS'])
            self.assertEqual(record['tests'][0]['seconds'], 9)
            self.assertEqual(record['environment'], 'UML')
