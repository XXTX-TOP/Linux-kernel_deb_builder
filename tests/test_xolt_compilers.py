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
                (d/'links.jsonl').write_text('{"output":"vmlinux","ns":1000000000,"exit":0}\n')
                (d/'linker.txt').write_text(setting)
            result = summarize(root)
            self.assertEqual([r['vmlinux_link_seconds'] for r in result['samples']], [1,1])
            self.assertIn('CONFIG_LD_VERSION', result['config_diff'])
            for changes in (dict(source='different'), dict(qemu_boot_passed=False), dict(ccache={'hits':1})):
                (d/'build-info.json').write_text(json.dumps(dict(build, **changes)))
                with self.assertRaises(ValueError):
                    summarize(root)
