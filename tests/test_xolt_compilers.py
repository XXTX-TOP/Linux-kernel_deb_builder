import json
import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
summarize = runpy.run_path(str(ROOT/'scripts/xolt/report.py'))['summarize']


class PairedCompilers(unittest.TestCase):
    def test_real_boot_cache_and_identical_inputs_required_for_measured_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for setting in ('clang-bfd', 'clang-lld'):
                d = root/setting
                d.mkdir()
                sample = dict(setting=setting, total_seconds=8, image='same', experiment='linker', order='ba')
                build = dict(source='kernel.org',version='1',arch='amd64',profile='minimal',parallel_jobs=4,
                             upstream_signer='maintainer', compile_seconds=3, package_seconds=2,
                             qemu_boot_passed=True, ccache=None)
                (d/'sample.json').write_text(json.dumps(sample))
                (d/'build-info.json').write_text(json.dumps(build))
                (d/'kernel.config').write_text('CONFIG_LD_VERSION='+setting+'\n')
                final_output = 'vmlinux' if setting == 'clang-bfd' else 'vmlinux.unstripped'
                (d/'links.jsonl').write_text(json.dumps(dict(output=final_output,ns=1000000000,exit=0))+'\n')
                (d/'linker.txt').write_text(setting)
            result = summarize(root)
            self.assertEqual([r['vmlinux_link_seconds'] for r in result['samples']], [1,1])
            self.assertIn('CONFIG_LD_VERSION', result['config_diff'])
            for changes in (dict(source='different'), dict(qemu_boot_passed=False), dict(ccache={'hits':1})):
                (d/'build-info.json').write_text(json.dumps(dict(build, **changes)))
                with self.assertRaises(ValueError):
                    summarize(root)


class QualifiedSourceImages(unittest.TestCase):
    def test_rejects_foreign_digests_or_missing_boot_evidence(self):
        tools = runpy.run_path(str(ROOT/'scripts/xolt/qualified.py'))
        repo = 'Owner/Project'
        sha = '1'*40
        image = 'ghcr.io/owner/project-xolt-gcc@sha256:'+'a'*64
        ok = dict(suite='xolt-source',commit=sha,arch='arm64',component='gcc',status='PASS',profile='generic',
                  image=image,tests=[dict(name=k,status='PASS') for k in tools['REQUIRED']])
        self.assertEqual(tools['identity'](ok,repo,sha,'arm64','gcc'),image)
        for change in (dict(tests=[]),dict(arch='amd64'),dict(image=image.replace('owner','foreign'))):
            with self.assertRaises(ValueError):
                tools['identity'](dict(ok,**change),repo,sha,'arm64','gcc')
