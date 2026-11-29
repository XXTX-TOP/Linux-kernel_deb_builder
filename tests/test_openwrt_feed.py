import json
import runpy
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch


class FeedProvenance(unittest.TestCase):
    def test_package_pair_and_content_are_bound_to_sdk_evidence(self):
        source = Path(__file__).resolve().parents[1] / 'openwrt'
        with patch.object(sys, 'path', [str(source), *sys.path]):
            mod = runpy.run_path(str(source / 'sdk-feed.py'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version, target = '25.12.6', 'x86/64'
            rows = []
            for pkg in mod['PACKAGES']:
                filename = pkg + '-1.0-r1.apk'
                (root / filename).write_bytes(b'fixture')
                rows.append(dict(name=filename, bytes=7, sha256=sha256(b'fixture').hexdigest()))
            info = dict(version=version, target=target, kernel={}, mode='sdk', signer=mod['BUILDSIGNER'], files=rows)
            (root / 'firmware.json').write_text(json.dumps(info))
            (root / 'report.json').write_text(json.dumps(dict(suite='OpenWrt', arch=target, version=version,
                                                              tests=[dict(name='sdk', status='PASS')])))
            (root / 'upstream-profiles.json').write_text(json.dumps(dict(version_number=version, target=target, linux_kernel={})))
            def build(dest):
                mod['prepare'](root, root, root / dest, 1, 'a'*40, 'x/y')
            build('good')
            self.assertEqual(json.loads((root / 'good/feed.json').read_text())['input_packages'], rows)
            (root / rows[0]['name']).write_text('changed')
            with self.assertRaisesRegex(ValueError, 'differs'):
                build('tampered')
            rows[0]['name'] = '../escape.apk'
            (root / 'firmware.json').write_text(json.dumps(info))
            with self.assertRaisesRegex(ValueError, 'Invalid SDK package set'):
                build('traversal')
