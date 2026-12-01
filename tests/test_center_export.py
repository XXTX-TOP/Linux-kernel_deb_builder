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

    def test_native_metadata_matches_validation_job_and_preserves_archive_provenance(self):
        cache = Path(self.temp)
        arch = "arm64"
        info = json.loads((SIGNED / "build-info-arm64.json").read_text())
        sha = info["tested_commit"]
        start, uploaded, stop = ("2026-11-30T12:00:00Z", "2026-11-30T12:01:00Z", "2026-11-30T12:02:00Z")
        log = (f"Testing debian:trixie-slim (sha256:{'a'*64}) on arm64\n"
               f"Install, initramfs, external module and purge passed: linux-image-{info['kernelrelease']} {info['deb_version']} (arm64)\n")
        blobs = {"build-info.json": json.dumps(info).encode(), "compatibility.log": log.encode(),
                 "kernel.config": b"CONFIG_MODULES=y\n", "ccache.txt": b"Hits: 3 / 4 (75%)\n"}
        blobs["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in blobs.items()).encode()
        def artifact(artifact_id, name, files):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as bundle:
                for filename, contents in files.items():
                    bundle.writestr(filename, contents)
            data = stream.getvalue()
            digest = hashlib.sha256(data).hexdigest()
            (cache / digest).write_bytes(data)
            return dict(id=artifact_id, name=name, size=len(data), created_at=uploaded, url=f"fixture/{artifact_id}",
                        expired=False, digest="sha256:" + digest, workflow_run=dict(id=11, head_sha=sha,
                                                                                    repository_id=7, head_repository_id=7))
        image = artifact(1, "linux-7.3.7-arm64", blobs)
        metadata = artifact(2, "metadata-7.3.7-arm64-generic", blobs)
        lab = artifact(3, "lab-report-compile", {
            "report.json": json.dumps(dict(schema_version=1, suite="compile", arch=arch,
                                           tests=[dict(name="modules", status="PASS", seconds=3)]))})
        job = dict(name="Validate 7.3.7 · arm64", conclusion="success", head_sha=sha, labels=["ubuntu-24.04-arm"],
                   run_attempt=1, started_at=start, completed_at=stop, id=4)
        run = dict(path=".github/workflows/build.yml", id=11, sha=sha, attempt=1, started_at=start,
                   url=self.run_url, jobs=[job], artifacts=[image, metadata, lab], conclusion="success")
        result = {key: [] for key in ("lab", "benchmarks", "configs", "compatibility", "compile_records")}
        self.module["collect_artifacts"](API, [run], cache, result)
        self.assertEqual((4, 1), (image["validated_job"], image["validated_attempt"]))
        record, = result["compile_records"]
        self.assertEqual((metadata["url"], 75.0), (record["url"], record["ccache_hit_percent"]))
        self.assertEqual(result["configs"][0]["values"]["CONFIG_MODULES"], "y")
        self.assertEqual("debian:trixie-slim", result["compatibility"][0]["distribution"])
        self.assertEqual("modules", result["lab"][0]["name"])
        metadata["created_at"] = "2026-11-30T11:01:00Z"
        result = {key: [] for key in result}
        self.module["collect_artifacts"](API, [run], cache, result)
        self.assertEqual(image["url"], result["compile_records"][0]["url"])
        image["workflow_run"]["head_sha"] = "0"*40
        result = {key: [] for key in result}
        self.module["collect_artifacts"](API, [run], cache, result)
        self.assertEqual([], result["compile_records"])

    def test_recovery_log_requires_one_architecture_and_a_completed_recovery(self):
        record = dict(path=".github/workflows/recover.yml", conclusion="success",
                      artifacts=[dict(name="recovered-7.3.7-amd64-generic", expired=False)],
                      jobs=[dict(conclusion="success", name="recover", id=66, url=self.run_url + "/job/66")])
        log = (f"Testing debian:trixie-slim (sha256:{'a'*64}) on amd64\n"
               "Install, initramfs, external module and purge passed: linux-image-7.3.7 7.3.7-10 (amd64)\n")
        rows = dict(compatibility=[])
        with patch.object(subprocess, "check_output", return_value=log.encode()) as download:
            self.module["recovery_checks"](API, record, rows)
            row, = rows["compatibility"]
            self.assertEqual(("recovery_job", "amd64"), (row["source_kind"], row["arch"]))
            record["artifacts"].append(dict(name="recovered-7.3.7-arm64-generic", expired=False))
            self.module["recovery_checks"](API, record, rows)
            download.assert_called_once()

    def test_analytics_snapshot_checks_producer_and_summary_identity(self):
        report = dict(schema_version=1, repository=PROJECT, source=self.run_url)
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as bundle:
            bundle.writestr("actions-analytics.json", json.dumps(report))
        raw = payload.getvalue()
        digest = hashlib.sha256(raw).hexdigest()
        cache = Path(self.temp)
        (cache / digest).write_bytes(raw)
        run = dict(self.run, id=111, path=".github/workflows/actions-analytics.yml", repository=dict(id=9))
        asset = dict(id=20, name="xao-analytics-111-1", expired=False, workflow_run=dict(head_sha=run["head_sha"]),
                     size_in_bytes=len(raw), digest="sha256:" + digest)
        runs = [dict(run, head_repository=dict(id=11)), run]
        self.responses[API + "/actions/workflows/4/runs?status=success&branch=triple&per_page=3"] = {"workflow_runs":runs}
        self.responses[API + "/actions/runs/111/artifacts?per_page=100"] = {"artifacts":[dict(asset, expired=True), asset]}
        with patch.dict(self.module, gh_api=self.responses.__getitem__):
            self.assertEqual([report], self.module["analytics_snapshot"](API, self.meta, cache))
            run["html_url"] += "/wrong"
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                self.module["analytics_snapshot"](API, self.meta, cache)

    def test_previous_pages_history_is_bounded_and_restricts_redirects(self):
        from urllib.error import HTTPError
        from unittest.mock import Mock

        stream = Mock()
        handler = []
        def opener(redirect):
            handler.append(redirect)
            return stream
        with patch.dict(self.module, build_opener=opener):
            stream.open.return_value = io.BytesIO(b'{"items":[]}')
            self.assertEqual({"items":[]}, self.module["previous_statistics"](PROJECT))
            stream.open.assert_called_once_with("https://owner.github.io/project/api/v1/statistics.json", timeout=20)
            with self.assertRaisesRegex(ValueError, "same GitHub Pages"):
                handler[0].redirect_request(None, None, 302, "", {}, "https://outside.example/data.json")
            stream.open.return_value = io.BytesIO(b'{"items":[]}')
            with self.assertRaisesRegex(ValueError, "too large"):
                self.module["previous_statistics"](PROJECT, limit=4)
            stream.open.side_effect = HTTPError("https://example.org/", 404, "", {}, None)
            self.assertIsNone(self.module["previous_statistics"](PROJECT))
