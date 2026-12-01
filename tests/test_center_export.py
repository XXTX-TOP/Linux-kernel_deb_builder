"""Exercise the public center export with real signatures and offline upstream responses."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TAG = 'kernel-v7.3.7-r1138'
SIGNED = ROOT / 'tests/fixtures' / TAG
PROJECT = 'owner/project'
REPO = f'https://github.com/{PROJECT}'
API = 'repos/' + PROJECT


class CenterExport(unittest.TestCase):
    def setUp(self):
        with patch.object(sys, 'path', [str(ROOT/'scripts'), *sys.path]):
            self.main = runpy.run_path(str(ROOT/'scripts/center-data.py'))['main']
        self.module = self.main.__globals__
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.output = Path(self.temp)/'output'
        self.run_url = REPO+'/actions/runs/111'
        self.meta = dict(id=9, default_branch='triple', full_name=PROJECT, private=False)
        self.run = dict(id=111, run_attempt=1, run_number=17, display_title='Linux 7.3.7', name='Build',
                        head_repository={'id':9}, head_branch='triple', head_sha='a'*40, conclusion='success',
                        html_url=self.run_url, run_started_at='2026-11-30T00:00:00Z', updated_at='2026-11-30T00:02:00Z',
                        event='workflow_dispatch', status='completed', path='.github/workflows/build.yml')
        files = [dict(name=p.name, size=p.stat().st_size, state='uploaded', download_count=2,
                      browser_download_url=f'{REPO}/releases/download/{TAG}/{p.name}') for p in SIGNED.iterdir()]
        self.release = dict(tag_name=TAG, published_at='2026-11-30', draft=False, prerelease=False, assets=files)
        self.responses = {
            API: self.meta, API+'/releases?per_page=100': [[self.release]],
            API+'/releases/latest': {'tag_name': TAG},
            API+'/actions/workflows?per_page=100': {'workflows':[dict(path=self.run['path'], id=3)]},
            API+'/actions/workflows/3/runs?branch=triple&per_page=18': {'workflow_runs':[
                self.run, dict(self.run, id=12, event='pull_request'), dict(self.run, id=13, head_branch='other')]},
            API+'/actions/artifacts?per_page=100': [{'artifacts':[]}],
            API+'/actions/runs/111/jobs?filter=all&per_page=100': [{'jobs':[
                dict(name='Compile 7.3.7 · amd64', html_url=self.run_url+'/job/1', id=1, status='completed',
                     conclusion='success', started_at='2026-11-30T00:00:00Z',completed_at='2026-11-30T00:02:00Z')]}],
            API+'/actions/workflows/actions-analytics.yml': {'id':4},
            API+'/actions/workflows/4/runs?status=success&branch=triple&per_page=3': {'workflow_runs':[]},
            'repos/cisagov/kev-data/contents/known_exploited_vulnerabilities.json': {'vulnerabilities':[]},
        }

    def export(self, tamper=False):
        execute = subprocess.run
        def download_or_execute(args, **kwargs):
            if args[0] != 'curl':
                return execute(args, **kwargs)
            url = args[-1]
            name = url.rsplit('/', 1)[1]
            self.assertEqual(url, f'{REPO}/releases/download/{TAG}/{name}')
            data = (SIGNED/name).read_bytes()
            if tamper and name == 'build-info-arm64.json':
                data += b' '
            Path(args[args.index('--output')+1]).write_bytes(data)
            return subprocess.CompletedProcess(args, 0)
        feed = {'latest_stable':{'version':'7.3.7'}, 'releases':[
            {'moniker':'stable','version':'7.3.7','released':{'isodate':'2026-11-30'}}]}
        with patch.dict(self.module, gh_api=lambda url, **kwargs: self.responses[url],
                        previous_statistics=lambda *args, **kwargs: None,
                        urlopen=lambda *args, **kwargs: io.BytesIO(json.dumps(feed).encode())), \
                patch.object(subprocess, 'run', side_effect=download_or_execute), \
                patch.object(sys, 'argv', ['center-data.py','--repository',PROJECT,'--output',str(self.output)]):
            self.main()

    @unittest.skipUnless(shutil.which('gpgv') and shutil.which('gpg'), 'requires GnuPG')
    def test_export_signed_architectures_upstream_and_trusted_runs(self):
        self.export()
        def rows(name):
            return json.loads((self.output/f'{name}.json').read_text())['items']
        self.assertTrue(rows('versions')[0]['latest_stable'])
        self.assertEqual([r['id'] for r in rows('builds')], [111])
        self.assertEqual(rows('builds')[0]['jobs'][0]['duration_seconds'], 120)
        self.assertTrue(rows('releases')[0]['signature_verified'])
        self.assertTrue(rows('releases')[0]['latest'])
        stats = rows('statistics')[0]
        self.assertEqual((stats['runs'], stats['success'], stats['downloads']), (1, 1, 8))
        records = {r['arch']:r for r in stats['compile_records']}
        self.assertEqual(set(records), {'amd64','arm64'})
        for arch, row in records.items():
            original = json.loads((SIGNED/f'build-info-{arch}.json').read_text())
            self.assertEqual(row['compile_seconds'], original['compile_seconds'])
            self.assertEqual(row['ccache_hit_percent'], original['ccache']['hit_percent'])
            self.assertEqual(row['url'], f'{REPO}/releases/download/{TAG}/build-info-{arch}.json')
        self.assertIn('CONFIG_SMP', next(r['values'] for r in rows('configs') if r['name']=='config'))
        self.assertEqual(rows('actions-analytics'), [])

    @unittest.skipUnless(shutil.which('gpgv') and shutil.which('gpg'), 'requires GnuPG')
    def test_corrupt_release_record_blocks_public_export(self):
        with self.assertRaises(ValueError):
            self.export(tamper=True)
        self.assertFalse(self.output.exists())

    def test_archive_cache_revalidated_on_every_read(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('report.json', '{"ok":true}')
            z.writestr('ignored','extra')
        data = archive.getvalue()
        digest = hashlib.sha256(data).hexdigest()
        row = dict(name='lab', id=4, digest='sha256:'+digest, size=len(data))
        def transfer(url, blob, **kwargs):
            self.assertEqual(url, API+'/actions/artifacts/4/zip')
            blob.write(data)
        cache = Path(self.temp)
        with patch.dict(self.module, download_artifact=transfer):
            files = self.module['artifact_files'](API, row, cache, {'report.json'})
        self.assertEqual(files, {'report.json': b'{"ok":true}'})
        path = cache/digest
        path.write_bytes(data+b'changed')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.module['artifact_files'](API, row, cache, {'report.json'})
        self.assertFalse(path.exists())
