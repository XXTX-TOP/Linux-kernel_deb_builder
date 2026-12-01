"""Exercise public feed and firmware metadata using the project's signed releases."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT/'tests/fixtures'
PROJECT = 'XXTX-TOP/Linux-kernel_deb_builder'


class PublishedFirmwareTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root/'api/v1').mkdir(parents=True)

    @unittest.skipUnless(shutil.which('gpgv') and shutil.which('gpg'),'requires GnuPG')
    def test_pages_requires_github_firmware_digest_to_match_project_signature(self):
        main=runpy.run_path(str(ROOT/'openwrt/public-index.py'))['main']
        tag='openwrt-v25.12.6-r46276913002'
        published=FIXTURES/tag
        info=json.loads((published/'upgrade.json').read_text())
        assets=[dict(name=i['name'],size=i['bytes'],digest='sha256:'+i['sha256']) for i in info['images']]
        assets += [dict(name=n) for n in ('upgrade.json','upgrade.json.sig','SHA256SUMS','SHA256SUMS.sig')]
        for a in assets:
            a.update(state='uploaded',browser_download_url=f'https://github.com/{PROJECT}/releases/download/{tag}/'+a['name'])
        row=dict(tag_name=tag,draft=False,prerelease=False,assets=assets,published_at='2026-11-29')
        def transport(*cmd,**kwargs):
            if cmd[:2]==('gh','api'):
                return subprocess.CompletedProcess(cmd,0,stdout=json.dumps([[dict(row,draft=True),row]]))
            if cmd[:3]==('gh','release','download'):
                shutil.copytree(published,cmd[cmd.index('-D')+1],dirs_exist_ok=True)
                return subprocess.CompletedProcess(cmd,0)
            return subprocess.run(cmd,check=True,**kwargs)
        out=self.root/'api/v1/openwrt-releases.json'
        with patch.dict(main.__globals__,run=transport):
            main(PROJECT,out)
            items=json.loads(out.read_text())['items']
            self.assertEqual([r['tag'] for r in items],[tag])
            self.assertEqual(items[0]['evidence'],info['evidence'])
            assets[0]['digest']='sha256:'+'0'*64
            out.unlink()
            with self.assertRaisesRegex(ValueError,'signed manifest'):
                main(PROJECT,out)
            self.assertFalse(out.exists())

    @unittest.skipUnless(shutil.which('gpgv') and shutil.which('gpg'),'requires GnuPG')
    def test_real_signed_sdk_feed_rejects_a_changed_package_before_index_update(self):
        main=runpy.run_path(str(ROOT/'openwrt/public-feeds.py'))['main']
        tag='openwrt-feed-v24.10.8-r46232448788'
        with tarfile.open(FIXTURES/(tag+'.tar.gz')) as t:
            files={p.name:t.extractfile(p).read() for p in t}
        assets=[dict(name=n,size=len(b),state='uploaded') for n,b in files.items()]
        row=dict(tag_name=tag,draft=False,prerelease=False,assets=assets,html_url=f'https://github.com/{PROJECT}/releases/tag/{tag}')
        execute=subprocess.run
        def transport(cmd,**kwargs):
            if cmd[:3]==['gh','release','download']:
                dest=cmd[cmd.index('--dir')+1]
                for name,data in files.items():
                    (dest/name).write_bytes(data)
                return subprocess.CompletedProcess(cmd,0)
            return execute(cmd,**kwargs)
        with patch.object(subprocess,'check_output',return_value=json.dumps([[row]])),patch.object(subprocess,'run',side_effect=transport):
            main(PROJECT,self.root)
            out=self.root/'api/v1/openwrt-feeds.json'
            result=json.loads(out.read_text())['items']
            self.assertEqual((result[0]['format'],result[0]['tag']),('ipk',tag))
            out.unlink()
            files[next(n for n in files if n.endswith('.ipk'))] += b'changed'
            with self.assertRaisesRegex(ValueError,'digest mismatch'):
                main(PROJECT,self.root)
            self.assertFalse(out.exists())

    @unittest.skipUnless(shutil.which('signify-openbsd'),'requires OpenBSD signify')
    def test_immortalwrt_uses_its_own_signed_catalog_and_rejects_an_unlisted_profile(self):
        build=runpy.run_path(str(ROOT/'immortalwrt/build.py'))['build']
        clients=build.__globals__['helpers']
        archive=FIXTURES/'immortalwrt-25.12.2-x86-64-catalog.tar.gz'
        with tarfile.open(archive) as t:
            files={p.name:t.extractfile(p).read() for p in t}
        def fetch(url,dest):
            self.assertTrue(url.startswith('https://downloads.immortalwrt.org/releases/25.12.2/targets/x86/64/'))
            dest.write_bytes(files[url.rsplit('/',1)[1]])
        out=self.root/'valid'
        with patch.object(clients,'fetch',side_effect=fetch):
            build('inspect','generic',self.root/'work',out)
            row=json.loads((out/'firmware.json').read_text())
            self.assertEqual((row['distribution'],row['version'],row['target']),('immortalwrt','25.12.2','x86/64'))
            self.assertTrue(row['kernel']['vermagic'])
            with self.assertRaisesRegex(ValueError,'Device missing'):
                build('inspect','unknown-fixture',self.root/'other',self.root/'unknown')
