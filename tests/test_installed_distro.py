from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest

REPORT = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/lab/installed-report.py'))['report']


class InstalledDistroEvidence(unittest.TestCase):
    def test_guest_retries_only_an_accelerator_startup_denial(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/lab/installed-qemu.sh'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, commands in {
                'timeout': 'shift 3; exec "$@"',
                'qemu-system-x86_64': 'echo "$2" >> calls; if [ "$2" = kvm ]; then echo "$FAILURE" >&2; exit 1; fi',
            }.items():
                stub = root / name
                stub.write_text('#!/bin/sh\n' + commands + '\n')
                stub.chmod(0o755)
            for error, expected in [('Could not access KVM kernel module: Permission denied', ['kvm','tcg']),
                                    ('sudo: a password is required', ['kvm','tcg']),
                                    ('unavailable virtual disk', ['kvm'])]:
                with self.subTest(error=error):
                    (root / 'calls').write_text('')
                    run = subprocess.run(['bash', str(script), 'base', '9m', 'kvm', tmp], cwd=root,
                                         env={**os.environ, 'PATH': tmp + os.pathsep + os.environ['PATH'],
                                              'GITHUB_ACTIONS': 'false', 'FAILURE': error})
                    self.assertEqual((root / 'calls').read_text().splitlines(), expected)
                    self.assertEqual(run.returncode, 0 if len(expected) == 2 else 1)
                    self.assertTrue((root / 'base-seconds.txt').read_text().strip().isdecimal())

    def test_openkylin_answers_reach_the_root_of_the_installer_media(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/lab/installed-media.sh'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / 'xorriso'
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > mapped-arguments\n')
            fake.chmod(0o755)
            subprocess.run(['bash', str(script), 'openkylin'], cwd=root, check=True,
                           env={**os.environ, 'PATH': tmp + os.pathsep + os.environ['PATH']})
            args = (root / 'mapped-arguments').read_text().splitlines()
            offset = args.index('-map')
            self.assertEqual(args[offset + 1:offset + 3], ['ky-installer.cfg', '/ky-installer.cfg'])
            cfg = (root / 'ky-installer.cfg').read_text().splitlines()
            for key in ('automatic-installation=1', 'ostree_value=true', 'devpath=/dev/vdb'):
                self.assertIn(key, cfg)

    def test_missing_installed_disk_evidence_never_becomes_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'installer-serial.log').write_text('XXTX_INSTALLED base deepin 25.3.0 6.12\n')
            result = REPORT('deepin-25', root)
            self.assertEqual([row['status'] for row in result['tests'][:3]], ['ERROR','SKIP','SKIP'])

    def test_rollback_requires_its_own_verified_boot_and_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for stage in ('base','updated','rollback'):
                (root/(stage+'.log')).write_text(f'XXTX_INSTALLED {stage} deepin 25.3.0 6.12\n')
            with (root/'updated.log').open('a') as out:
                print('XXTX_UPDATED_MARKER_OK',file=out)
            (root/'updated-seconds.txt').write_text('72\n')
            result = REPORT('deepin-25',root)
            self.assertEqual([row['seconds'] for row in result['tests'][:3]], [None,72,None])
            self.assertEqual([row['status'] for row in result['tests'][:3]], ['PASS','PASS','ERROR'])
