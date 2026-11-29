import hashlib
import json
import runpy
import tempfile
import unittest
import zipfile
from pathlib import Path


PROFILE = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/xolt/source-profile.py'))


class ProfileEvidence(unittest.TestCase):
    def test_exact_training_inputs_before_commands_run(self):
        log = """2026-11-29T14:52:56.000Z ##[group]Run result=$(python3 scripts/xolt/source-plan.py "$COMPONENT" "$ARCH" "$SELECTED")
2026-11-29T14:52:57.001Z env:
2026-11-29T14:52:57.002Z   ARCH: arm64
2026-11-29T14:52:57.003Z   COMPONENT: clang
2026-11-29T14:52:57.004Z   SELECTED: pgo-lto-bolt
2026-11-29T14:52:57.005Z   EXACT: 7.3.6
2026-11-29T14:52:57.006Z ##[endgroup]
2026-11-29T14:52:57.007Z   ARCH: amd64"""
        PROFILE['validate_header'](log, 'arm64', '7.3.6')
        for arch, version in [('arm64', '7.3.7'), ('amd64', '7.3.6')]:
            with self.assertRaises(ValueError):
                PROFILE['validate_header'](log, arch, version)
        with self.assertRaises(ValueError):
            PROFILE['validate_header'](log + log, 'arm64', '7.3.6')

    def test_profile_bytes_digest_and_identity(self):
        expected = dict(arch='arm64', version='7.3.6')
        for case in ['safe', 'legacy', 'foreign', 'bad-checksum', 'extra']:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                output = base / 'profile'
                output.mkdir()
                files = {'kernel.profdata': b'profile', 'profile.txt': b'details'}
                if case != 'legacy':
                    files['training-info.json'] = json.dumps(dict(expected, arch='amd64') if case == 'foreign' else expected).encode()
                sums = ''.join(hashlib.sha256(data).hexdigest() + '  ' + key + '\n' for key, data in files.items())
                files['SHA256SUMS'] = (sums if case != 'bad-checksum' else 'bad').encode()
                if case == 'extra':
                    files['../extra'] = b'X'
                with zipfile.ZipFile(base / 'bundle.zip', 'w') as z:
                    for key, data in files.items():
                        z.writestr(key, data)
                if case in ('safe', 'legacy'):
                    self.assertEqual(PROFILE['unpack'](base / 'bundle.zip', output, expected), case == 'safe')
                else:
                    with self.assertRaises(ValueError):
                        PROFILE['unpack'](base / 'bundle.zip', output, expected)
