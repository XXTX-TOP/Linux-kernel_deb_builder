import contextlib
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


def archive(name, data):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as out:
        out.writestr(name, json.dumps(data))
    return stream.getvalue()


class BenchmarkConfirmation(unittest.TestCase):
    def setUp(self):
        self.script = SCRIPTS / 'lab-confirm-input.py'
        self.run = {'id': 15, 'head_sha': 'a' * 40, 'path': '.github/workflows/build-benchmark.yml',
                    'event': 'workflow_dispatch', 'head_branch': 'triple', 'head_repository': {'id': 7},
                    'conclusion': 'success', 'html_url': 'https://github.com/o/r/actions/runs/15'}
        self.rec = {'dimension': 'jobs', 'setting': '5', 'status': 'PASS', 'median_seconds': 40, 'next_median_seconds': 50}
        self.report = {'recommendations': [self.rec], 'arch': 'arm64', 'profile': 'minimal', 'suite': 'build-performance',
                       'compiler': 'gcc', 'version': '7.3.7', 'commit': self.run['head_sha'], 'status': 'PASS', 'run_id': 15, 'stage': 'jobs'}
        self.blob = archive('report.json', self.report)
        self.item = {'name': 'lab-report-build-arm64-minimal-gcc-controlled', 'id': 88, 'expired': False,
                     'size_in_bytes': len(self.blob), 'digest': 'sha256:' + hashlib.sha256(self.blob).hexdigest()}

    def invoke(self, items=None, blob=None):
        data = self.blob if blob is None else blob
        def json_api(cmd, **kwargs):
            path = cmd[-1]
            if path == 'repos/o/r':
                return json.dumps({'id': 7, 'default_branch': 'triple'})
            if path.endswith('/15'):
                return json.dumps(self.run)
            self.assertEqual(path, 'repos/o/r/actions/runs/15/artifacts?per_page=100')
            return json.dumps({'artifacts': [self.item] if items is None else items})

        def download(cmd, *, stdout, **kwargs):
            self.assertEqual(cmd[-1], 'repos/o/r/actions/artifacts/88/zip')
            stdout.write(data)
            return subprocess.CompletedProcess(cmd, 0)

        with tempfile.TemporaryDirectory() as name:
            out = Path(name) / 'result.json'
            args = [str(self.script), '15', 'arm64', 'gcc', '7.3.7', str(out)]
            with patch.dict(os.environ, GITHUB_REPOSITORY='o/r'), patch.object(sys, 'argv', args), patch.object(sys, 'path', [str(SCRIPTS), *sys.path]), patch('subprocess.check_output', json_api), patch('subprocess.run', download):
                runpy.run_path(str(self.script), run_name='__main__')
            return json.loads(out.read_text())

    def test_verified_measurement_selects_only_supported_settings_on_same_target(self):
        result = self.invoke()
        self.assertEqual((result['key'], result['value'], result['digest']), ('BUILD_JOBS', '5', self.item['digest']))
        self.assertAlmostEqual(result['observed_gain'], .2)
        self.assertIsNone(self.invoke([])['key'])
        self.run['head_repository'] = {'id': 8}
        with self.assertRaisesRegex(ValueError, 'default-branch'):
            self.invoke()

    def test_modified_or_ambiguous_archives_are_rejected_before_using_measurements(self):
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            self.invoke([self.item, self.item])
        with self.assertRaisesRegex(ValueError, 'size or digest'):
            self.invoke([dict(self.item, digest=None)])
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.invoke(blob=self.blob + b'!')
        foreign = archive('report.json', dict(self.report, version='7.3.6'))
        metadata = dict(self.item, digest='sha256:' + hashlib.sha256(foreign).hexdigest(), size_in_bytes=len(foreign))
        with self.assertRaisesRegex(ValueError, 'identity mismatch'):
            self.invoke([metadata], foreign)

    def test_slower_equal_negative_and_nonfinite_timings_never_become_production_recommendations(self):
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
            tool = runpy.run_path(str(self.script))
        for current, baseline in [(50, 50), (51, 50), (0, 50), (-1, 50), (2, float('inf')), (float('nan'), 50)]:
            row = dict(self.rec, median_seconds=current, next_median_seconds=baseline)
            with self.subTest(current=current, baseline=baseline):
                self.assertIsNone(tool['recommendation']({'recommendations': [row]}, self.run, 'digest'))


class NativeArtifactTransport(unittest.TestCase):
    def test_download_requires_an_exact_size_digest_and_single_named_receipt(self):
        tool = runpy.run_path(str(SCRIPTS / 'validated_artifacts.py'))
        for name in ['build-provenance.json', 'elsewhere/build-provenance.json']:
            blob = archive(name, {'version': '7.3.7'})
            row = {'id': 4, 'size_in_bytes': len(blob), 'digest': 'sha256:' + hashlib.sha256(blob).hexdigest()}
            with patch('subprocess.check_output', return_value=blob):
                if name.startswith('elsewhere'):
                    with self.assertRaisesRegex(ValueError, 'receipt ZIP'):
                        tool['receipt_json']('o/r', row)
                else:
                    self.assertEqual(tool['receipt_json']('o/r', row)['version'], '7.3.7')
                with self.assertRaisesRegex(ValueError, 'differs'):
                    tool['receipt_json']('o/r', dict(row, size_in_bytes=len(blob) + 1))
                with self.assertRaisesRegex(ValueError, 'Invalid validation receipt'):
                    tool['receipt_json']('o/r', dict(row, size_in_bytes=0))

    def test_download_cli_binds_commit_job_id_and_digest_before_unpack(self):
        sha = 'a' * 40
        repo = {'id': 3, 'full_name': 'o/r'}
        run = {'id': 15, 'repository': repo, 'head_repository': repo, 'head_sha': sha, 'run_attempt': 1}
        row = {'name': 'linux-7.3.7-amd64', 'expired': False, 'id': 55, 'created_at': '2025-01-01T00:01:00Z', 'digest': 'sha256:' + 'a' * 64}
        job = {'name': 'kernel / Validate 7.3.7 · amd64', 'conclusion': 'success', 'head_sha': sha, 'labels': ['ubuntu-24.04'],
               'run_attempt': 1, 'id': 19, 'started_at': '2025-01-01T00:00:00Z', 'completed_at': '2025-01-01T00:02:00Z'}
        def api(cmd, **kwargs):
            if '/artifacts?' in cmd[-1]:
                return json.dumps([{'artifacts': []}, {'artifacts': [row]}])
            if '/jobs?' in cmd[-1]:
                return json.dumps([{'jobs': [job]}])
            return json.dumps(run)

        script = SCRIPTS / 'validated_artifacts.py'
        args = [str(script), '--run-id', '15', '--sha', sha, '--attempt', '1', '--arch', 'amd64',
                '--profile', 'generic', '--version', '7.3.7', '--unpack', 'stage']
        with patch.dict(os.environ, GITHUB_REPOSITORY='o/r'), patch('subprocess.check_output', api), patch('subprocess.run') as unpack, patch.object(sys, 'argv', args), contextlib.redirect_stdout(io.StringIO()) as out:
            runpy.run_path(str(script), run_name='__main__')
            self.assertEqual(json.loads(out.getvalue())['validation_job_id'], 19)
            self.assertEqual(unpack.call_args.args[0][-3:], ['55', row['digest'], Path('stage')])
            for update in [{'run_attempt': 0}, {'head_sha': 'bad'}, {'repository': {'id': 4, 'full_name': 'foreign/repo'}}]:
                with self.subTest(update=update), patch.dict(run, update), self.assertRaisesRegex(SystemExit, 'Invalid native artifact'):
                    runpy.run_path(str(script), run_name='__main__')
