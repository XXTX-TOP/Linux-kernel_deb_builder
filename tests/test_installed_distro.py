from pathlib import Path
import runpy
import tempfile
import unittest

REPORT = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/lab/installed-report.py'))['report']


class InstalledDistroEvidence(unittest.TestCase):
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
            result = REPORT('deepin-25',root)
            self.assertEqual([row['status'] for row in result['tests'][:3]], ['PASS','PASS','ERROR'])
