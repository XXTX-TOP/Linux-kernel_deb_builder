import importlib.util
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('build', ROOT/'openwrt/build.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
with patch.dict(sys.modules, {'build':build}):
    matches = runpy.run_path(str(ROOT/'openwrt/reuse.py'))['matches']


class FirmwareReuse(unittest.TestCase):
    def test_a_different_recipe_digest_or_provenance_is_a_miss(self):
        repo = 'example/repo'
        expected = dict(version='25.12.6',recipe='recipe hash', features=['sqm'], mode='full')
        tag = 'openwrt-v25.12.6-r12'
        name = 'test.img.gz'
        sha = 'b'*64
        info = dict(expected, run_id=12, evidence=f'https://github.com/{repo}/actions/runs/12',
                    images=[dict(name=name,sha256=sha,bytes=27)])
        asset = dict(name=name,state='uploaded',browser_download_url=f'https://github.com/{repo}/releases/download/{tag}/{name}',
                     digest='sha256:'+sha,size=27)
        row = dict(tag_name=tag,assets=[asset])
        self.assertTrue(matches(info,expected,row,repo))
        for change in (dict(features=[]),dict(run_id=13),dict(images=[]),dict(recipe='old'),dict(mode='sdk')):
            self.assertFalse(matches(dict(info,**change),expected,row,repo))
        self.assertFalse(matches(info,expected,dict(row,assets=[dict(asset,digest='sha256:'+'a'*64)]),repo))
