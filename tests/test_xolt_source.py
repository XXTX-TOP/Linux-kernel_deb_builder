"""Exercise native source build modes, signed release pins and the promotion-report failure path."""
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = runpy.run_path(str(ROOT / 'scripts/xolt/source-plan.py'))


class SourceToolchainTests(unittest.TestCase):
    def test_native_component_and_profile_selection(self):
        plan = SOURCE['plan']
        self.assertTrue(plan('clang', 'arm64', 'default')['training'])
        self.assertEqual(plan('gcc', 'amd64', 'default')['optimization'], 'pgo-lto')
        self.assertEqual(plan('binutils', 'arm64', 'default')['compiler'], 'gcc')
        self.assertFalse(plan('clang', 'amd64', 'lto')['training'])
        for args in [('gcc', 'amd64', 'pgo-lto-bolt'), ('binutils', 'amd64', 'pgo'), ('clang', 'riscv64', 'pgo')]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan(*args)

    def test_reviewed_release_and_recipe_pins(self):
        entries = SOURCE['LOCK']
        for name, item in entries.items():
            self.assertTrue(item['url'].startswith('https://'))
            size = 128 if item['checksum'].startswith('sha512:') else 64
            self.assertRegex(item['checksum'].split(':', 1)[1], rf'^[a-f0-9]{{{size}}}$')
            if name == 'tc-build':
                self.assertTrue(re.fullmatch('[0-9a-f]{40}', item['version']))
                self.assertIn(item['version'], item['url'])
            else:
                self.assertRegex(item['signer'], r'^[A-F0-9]{40}$')

    def test_signed_oci_subject_must_be_attested_by_this_exact_run_attempt(self):
        signing_run = runpy.run_path(str(ROOT / 'scripts/xolt/qualified.py'))['signing_run']
        expected = 'https://github.com/test/repo/actions/runs/12/attempts/1'
        statement = dict(predicate=dict(runDetails=dict(metadata=dict(invocationId=expected))))
        verified = [dict(verificationResult=dict(statement=statement))]
        self.assertTrue(signing_run(verified, expected))
        self.assertFalse(signing_run(verified, expected[:-1] + '2'))
        self.assertFalse(signing_run([{}], expected))

    def test_candidate_recovery_rejects_unrelated_digest_commit_and_config(self):
        identity = runpy.run_path(str(ROOT / 'scripts/xolt/source-recover.py'))['identity']
        repo, sha = 'owner/repo', 'a' * 40
        report = dict(suite='xolt-source', component='gcc', optimization='pgo-lto', arch='amd64', version='7.3.6',
                      commit=sha, image='ghcr.io/owner/repo-xolt-gcc@sha256:' + '5' * 64)
        args = (repo, sha, 'gcc', 'pgo-lto', 'amd64', '7.3.6')
        self.assertEqual(identity(report, *args), report['image'])
        for wrong in [dict(image='ghcr.io/unrelated/image:latest'), dict(arch='arm64'), dict(commit='c' * 40),
                      dict(source_commit='b' * 40)]:
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                identity({**report, **wrong}, *args)

    @unittest.skipUnless(shutil.which('jq'), 'external jq required')
    def test_different_component_image_does_not_reach_kernel_or_produce_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, RUNNER_TEMP=tmp, GITHUB_REPOSITORY='owner/repo', GITHUB_SHA='a' * 40, COMPONENT='gcc',
                       IMAGE='ghcr.io/owner/repo-xolt-clang@sha256:' + '0' * 64, VERSION='7.3.6', ARCH='amd64',
                       COMPILER='gcc', OPTIMIZATION='pgo-lto')
            cmd = subprocess.run(['bash', 'scripts/xolt/source-kernel.sh'], cwd=ROOT, env=env, capture_output=True)
            self.assertNotEqual(cmd.returncode, 0)
            record = json.loads((Path(tmp) / 'xolt-kernel/evidence/report.json').read_text())
            self.assertEqual((record['schema_version'], record['status'], record['tests'][0]['name']), (1, 'FAIL', 'identity'))
