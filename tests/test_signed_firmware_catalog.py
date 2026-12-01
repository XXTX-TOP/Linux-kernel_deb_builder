"""Check catalog-mode exports against an upstream-signed, offline OpenWrt snapshot."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import shutil
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT/'openwrt/build.py'))['main']
VERSION = '25.12.6'
TARGET = 'x86/64'
URL = f'https://downloads.openwrt.org/releases/{VERSION}/targets/{TARGET}/'
ARCHIVE = ROOT/'tests/fixtures/openwrt-25.12.6-x86-64-catalog.tar.gz'


@unittest.skipUnless(shutil.which('gpgv') and shutil.which('gpg'), 'requires GnuPG')
class SignedCatalog(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.files = {}
        with tarfile.open(ARCHIVE) as archive:
            for entry in archive:
                self.files[entry.name] = archive.extractfile(entry).read()

    def catalog(self):
        def fetch(url, path):
            self.assertTrue(url.startswith(URL))
            path.write_bytes(self.files[url.removeprefix(URL)])
        out = self.temp/'published'
        with patch.object(sys, 'argv', ['build.py','catalog','--target',TARGET,'--version',VERSION,
                                       '--output',str(out),'--work',str(self.temp/'work')]), \
                patch.dict(BUILD.__globals__, fetch=fetch):
            BUILD()
        return out

    def test_signed_catalog_proves_source_and_exact_target(self):
        out = self.catalog()
        self.assertEqual({p.name for p in out.iterdir()}, {'upstream-'+n for n in self.files})
        profile = json.loads((out/'upstream-profiles.json').read_bytes())
        self.assertEqual((profile['target'], profile['version_number']), (TARGET,VERSION))
        sums = BUILD.__globals__['checksums'](out/'upstream-sha256sums')
        for name in ('feeds.buildinfo','config.buildinfo','profiles.json','version.buildinfo'):
            self.assertEqual(sums[name],hashlib.sha256((out/('upstream-'+name)).read_bytes()).hexdigest())

    def test_modified_profile_is_rejected_before_copy(self):
        self.files['profiles.json'] += b' '
        with self.assertRaisesRegex(ValueError, 'Checksum mismatch for profiles.json'):
            self.catalog()
        self.assertEqual(list((self.temp/'published').iterdir()), [])

    def test_cached_tool_bytes_are_rechecked_before_unpack(self):
        cache = self.temp/'cache'
        cache.mkdir()
        name = 'openwrt-sdk-test.Linux-x86_64.tar.xz'
        payload = b'fixture compiler flags\n'
        with tarfile.open(cache/name, 'w:xz') as archive:
            item = tarfile.TarInfo('upstream/sdk.config')
            item.size = len(payload)
            archive.addfile(item, io.BytesIO(payload))
        expected = hashlib.sha256((cache/name).read_bytes()).hexdigest()
        def forbidden(*args):
            self.fail('Verified cached tool triggered another network fetch')
        module = BUILD.__globals__
        with patch.dict(module, fetch=forbidden):
            tool = module['tool_archive'](URL,{name:expected},'sdk',self.temp,cache)
        self.assertEqual((tool/'sdk.config').read_bytes(), payload)
        (cache/name).write_bytes(b'corrupt cache')
        with patch.dict(module, fetch=lambda url,dest:dest.write_bytes(b'wrong upstream content')):
            with self.assertRaisesRegex(ValueError,'Checksum mismatch'):
                module['tool_archive'](URL,{name:expected},'sdk',self.temp,cache)

    def test_release_requires_matching_firmware_and_unambiguous_network_checks(self):
        firmware=self.temp/'firmware'
        network=self.temp/'network'
        firmware.mkdir()
        network.mkdir()
        profile=json.loads(self.files['profiles.json'])
        img=next(i for i in profile['profiles']['generic']['images'] if i.get('type')=='combined')
        name=img['name']
        content=b'local test image'
        (firmware/name).write_bytes(content)
        (firmware/'upstream-profiles.json').write_bytes(self.files['profiles.json'])
        (firmware/'upstream-sha256sums').write_bytes(self.files['sha256sums'])
        sha=hashlib.sha256(content).hexdigest()
        data=dict(version=VERSION,target=TARGET,device='generic',mode='imagebuilder',signer=BUILD.__globals__['BUILDSIGNER'],
                  kernel=profile['linux_kernel'],edition='virtual',features=[],seconds=15, files=[dict(name=name,bytes=len(content),sha256=sha)])
        (firmware/'firmware.json').write_text(json.dumps(data))
        (network/'network-complete').touch()
        (network/'passed.tsv').write_text(''.join(n+'\t3\n' for n in
            ('LAN DHCP','IPv4 NAT forwarding','Forwarded DNS','tcp throughput','udp throughput')))
        for protocol in ('tcp','udp'):
            (network/(protocol+'.json')).write_text('{"end":{"sum":{"bits_per_second":15000000}}}')
        import subprocess
        subprocess.run([sys.executable,ROOT/'openwrt/report.py',firmware,network,TARGET,VERSION,'imagebuilder','success'],check=True)
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        args=[sys.executable,ROOT/'openwrt/release.py',firmware,network,'3',head,'owner/project']
        subprocess.run(args,check=True,cwd=ROOT)
        manifest=json.loads((firmware/'upgrade.json').read_text())
        self.assertEqual(manifest['images'][0]['sha256'],sha)
        self.assertEqual((manifest['run_id'],manifest['build_commit']), (3,head))
        (firmware/'upgrade.json').unlink()
        report=json.loads((network/'report.json').read_text())
        report['tests'].insert(0,dict(name='LAN DHCP',status='FAIL',seconds=0,detail='lease timed out'))
        (network/'report.json').write_text(json.dumps(report))
        err=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
        self.assertNotEqual(err.returncode,0)
        self.assertIn('duplicate network test',err.stderr)
