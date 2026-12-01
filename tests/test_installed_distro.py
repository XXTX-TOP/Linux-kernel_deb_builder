from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest

REPORT = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/lab/installed-report.py'))['report']


class InstalledDistroEvidence(unittest.TestCase):
    def test_guest_requests_the_named_service_only_once_per_real_entry(self):
        disk = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/lab/installed-disk.py'))
        observe = disk['observe_kernel_lines']
        original = "menuentry native {\n linux /vmlinuz root=LABEL=sys ostree=auto\n initrd /initrd\n}\n"
        updated, changed = observe(original)
        self.assertTrue(changed)
        self.assertEqual(updated.count('systemd.wants=xxtx-installed-trial.service'), 1)
        self.assertEqual(observe(updated), (updated, False))
        self.assertIn(b'ExecStart=/bin/bash /etc/xxtx-lab/installed-observe', disk['UNIT_TEXT'])
        bls = "linux /ostree/kernel\noptions ostree=/ostree/deploy root=UUID=0\ninitrd /ostree/initramfs\n"
        updated, changed = observe(bls, bls=True)
        self.assertTrue(changed)
        self.assertEqual(updated.splitlines()[0], "linux /ostree/kernel")
        self.assertEqual(updated.count('systemd.wants='), 1)

    def test_phase_receipt_follows_vendor_progress_without_a_newline(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/lab/installed-observe.sh'
        footer = script.read_text().split('\nsync\n')[-1]
        result = subprocess.check_output(['bash', '-c', 'stage=updated; ID=openkylin; printf "*n*n"; ' + footer], text=True)
        self.assertIn('XXTX_PHASE_DONE updated openkylin', result.splitlines())

    def test_the_guest_and_host_use_a_dedicated_observer_uart(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts/lab'
        machine = (scripts / 'installed-machine.sh').read_text()
        observer = (scripts / 'installed-observe.sh').read_text()
        self.assertIn('-serial stdio', machine)
        self.assertIn('-serial "file:$out/$stage-observer.log"', machine)
        self.assertIn('exec >/dev/ttyS1 2>&1', observer)
        self.assertNotIn('/dev/ttyS0', observer)

    def test_offline_local_deb_keeps_the_apt_file_method_available(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts/lab'
        observer = (scripts / 'installed-observe.sh').read_text().replace('\\\n', ' ')
        install, = [line for line in observer.splitlines() if 'apt-get ' in line]
        self.assertIn('Dir::Etc::sourcelist=/dev/null', install)
        self.assertIn('Dir::Etc::sourceparts=-', install)
        self.assertTrue(install.endswith('install /etc/xxtx-lab/marker.deb'))
        self.assertNotIn('--no-download', install)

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

    def test_openkylin_answers_preserve_the_original_casper_medium(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/lab/installed-media.sh'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'media.iso').write_bytes(b'verified publisher medium')
            subprocess.run(['bash', str(script), 'openkylin'], cwd=root, check=True)
            self.assertEqual((root / 'media.iso').read_bytes(), b'verified publisher medium')
            self.assertFalse((root / 'install.iso').exists())
            cfg = (root / 'ky-installer.cfg').read_text().splitlines()
            for key in ('automatic-installation=1', 'ostree_value=true', 'devpath=/dev/vdb'):
                self.assertIn(key, cfg)
            # The OSTree backend supplies its own mount root after partitioning.
            self.assertFalse(any(line.startswith('new-root=') for line in cfg))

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

    def test_project_trial_requires_exact_kernel_and_explicit_completion_on_every_boot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "expected-project-release").write_text("7.3-project")
            def receipt(stage, kernel):
                return (f"XXTX_INSTALLED {stage} deepin 25.3 {kernel}\n"
                        f"XXTX_KERNEL_IDENTITY {stage} {kernel}\nXXTX_PHASE_DONE {stage} deepin\n")
            for stage, kernel in (("base", "6.12"), ("updated", "7.3-project"), ("rollback", "6.12")):
                (root / (stage + ".log")).write_text(receipt(stage, kernel))
            def statuses():
                return [row["status"] for row in REPORT("deepin-25", root)["tests"][:3]]
            self.assertEqual(statuses(), ["PASS"] * 3)
            (root / "rollback.log").write_text(receipt("rollback", "6.13"))
            self.assertEqual(statuses(), ["PASS", "PASS", "ERROR"])
            (root / "updated.log").write_text(receipt("updated", "6.12") + "XXTX_UPDATED_MARKER_OK\n")
            self.assertEqual(statuses(), ["PASS", "ERROR", "SKIP"])
            (root / "base.log").write_text("XXTX_INSTALLED base deepin 25.3 6.12\n")
            self.assertEqual(statuses(), ["ERROR", "SKIP", "SKIP"])
