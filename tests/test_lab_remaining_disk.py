import json
import os
import runpy
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/lab/installed-disk.py'


class InstalledGuestDisk(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.output = self.root / 'out'
        self.guest = MagicMock()
        self.guest.list_filesystems.return_value = {'/dev/vda1': 'ext4', '/dev/vda2': 'swap'}
        self.guest.ls.return_value = ['etc', 'boot']
        self.guest.realpath.side_effect = lambda path: path
        self.guest.is_file.side_effect = lambda name: name == '/boot/grub/grub.cfg'
        self.guest.glob_expand.side_effect = lambda pat: ['/boot/loader/entries/vendor.conf'] if pat.startswith('/boot/loader') else []
        self.guest.read_file.side_effect = lambda path: b'options quiet\n' if path.endswith('.conf') else b'linux /vmlinuz root=/dev/vda1\n'
        self.guest.is_dir.side_effect = lambda name: name in ('/etc', '/etc/systemd/system')
        self.guestfs = MagicMock()
        self.guestfs.GuestFS.return_value = self.guest

    def instrument(self, stage, project=True):
        bundle = self.root / 'bundle'
        bundle.mkdir(exist_ok=True)
        (bundle / 'linux-image-7.deb').touch()
        (bundle / 'build-info.json').write_text('{"kernelrelease":"7.3.7-project"}')
        args = [str(SCRIPT), str(self.root / 'disk.qcow2'), str(self.output), 'deepin', stage]
        with patch.dict(os.environ, PROJECT_BUNDLE=str(bundle) if project else ''), patch.dict(sys.modules, guestfs=self.guestfs), patch.object(sys, 'argv', args):
            runpy.run_path(str(SCRIPT), run_name='__main__')

    def test_project_boot_observer_instruments_only_the_writable_guest_and_normal_boot_entries(self):
        self.instrument('base')
        inventory = json.loads((self.output / 'base-disk.json').read_text())
        self.assertEqual(inventory['observers'], [['/dev/vda1', '/etc']])
        self.assertEqual(len(inventory['loader_entries']), 2)
        self.guest.mount.assert_called_once_with('/dev/vda1', '/')
        self.guest.close.assert_called_once()
        self.guest.ln_sf.assert_called_once_with('../xxtx-installed-trial.service', '/etc/systemd/system/multi-user.target.wants/xxtx-installed-trial.service')
        self.assertEqual((self.output / 'expected-project-release').read_text(), '7.3.7-project\n')
        self.assertEqual((self.output / 'base-vda1-vendor.conf').read_text(), 'options quiet\n')
        self.assertIn('/etc/xxtx-lab/image.deb', [call.args[1] for call in self.guest.upload.call_args_list])
        self.guest.reset_mock()
        self.instrument('rollback')
        self.assertNotIn('/etc/xxtx-lab/image.deb', [call.args[1] for call in self.guest.upload.call_args_list])

    def test_immutable_repository_and_missing_boot_entries_leave_diagnostics(self):
        for redirected in ('/sysroot/ostree/repo/objects/etc', '/usr/share/defaults/etc'):
            with self.subTest(redirected=redirected):
                self.guest.realpath.side_effect = lambda _, resolved=redirected: resolved
                with self.assertRaisesRegex(ValueError, 'no writable'):
                    self.instrument('base', project=False)
                self.assertEqual(json.loads((self.output / 'base-disk.json').read_text())['observers'], [])
        self.guest.realpath.side_effect = lambda path: path
        self.guest.read_file.side_effect = lambda _: b'# comment\n'
        with self.assertRaisesRegex(ValueError, 'kernel entry'):
            self.instrument('base', project=False)
        self.assertEqual(json.loads((self.output / 'base-disk.json').read_text())['loader_entries'], [])
        self.assertFalse((self.output / 'expected-project-release').exists())

    def test_read_failure_still_unmounts_and_closes_disk(self):
        self.guest.read_file.side_effect = RuntimeError('I/O error')
        with self.assertRaisesRegex(RuntimeError, 'I/O error'):
            self.instrument('base')
        self.guest.umount_all.assert_called_once()
        self.guest.close.assert_called_once()
        self.assertTrue((self.output / 'base-disk.json').is_file())

    def test_observer_rejects_non_systemd_partitions(self):
        module = runpy.run_path(str(SCRIPT))
        self.guest.is_dir.side_effect = lambda _: False
        self.assertFalse(module['install_observer'](self.guest, '/etc', types.SimpleNamespace()))
        self.guest.upload.assert_not_called()
