"""Use a tiny C program to verify Lab measurement and cache handling without a kernel download."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
LAB = runpy.run_path(str(ROOT/'scripts/lab-build.py'))
MAKEFILE = """
.PHONY: prepare olddefconfig init/main.o
prepare olddefconfig:
	@test -s "$(O)/.config"
init/main.o: $(O)/init/main.o $(O)/kernel/time/time.o
$(O)/init/main.o $(O)/kernel/time/time.o: fixture.c
	@mkdir -p "$(dir $@)"
	$(CC) -c "$<" -o "$@"
"""


@unittest.skipUnless(shutil.which('make') and shutil.which('cc'), 'requires a native C compiler and make')
class NativeBuildLab(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.arch = subprocess.check_output(['dpkg','--print-architecture'], text=True).strip() if sys.platform=='linux' else 'amd64'
        if self.arch not in ('amd64','arm64'):
            self.skipTest('Debian or x86 development host required')
        self.out = self.root/'results'
        self.out.mkdir()
        self.work = self.root/'work'
        self.work.mkdir()
        self.stack = self.enterContext(ExitStack())
        self.stack.enter_context(patch.dict(os.environ, ARCH=self.arch, PROFILE='minimal', COMPILER='cc',
            STAGE='incremental', VERSION='7.3.7', WORKLOAD='sample', REPEATS='2', SOURCE='offline-test-fixture',
            GITHUB_RUN_ID='100', GITHUB_SHA='e'*40, CACHE_CELL='controlled'))
        if sys.platform != 'linux' or not shutil.which('ccache'):
            read_text = Path.read_text
            capture = subprocess.check_output
            def read(path, *args, **kwargs):
                if str(path)=='/proc/meminfo':
                    return 'MemTotal: 9000000 kB\nMemAvailable: 8000000 kB\n'
                return read_text(path, *args, **kwargs)
            def host(command, *args, **kwargs):
                # Linux host inventory only. All compiles run the host's native make and compiler.
                values = {'ccache':'unused for uncached fixture', 'dpkg-deb':'unused for sample',
                          'lscpu':'{"lscpu":[{"field":"Model name:","data":"unit-test host"}]}', 'nproc':'4', 'dpkg':self.arch}
                if command[0] in values:
                    return values[command[0]] if kwargs.get('text') else values[command[0]].encode()
                return capture(command, *args, **kwargs)
            self.stack.enter_context(patch.object(Path, 'read_text', read))
            self.stack.enter_context(patch.object(subprocess, 'check_output', side_effect=host))
        self.lab = LAB['BuildLab'](self.work, self.out)

    def seed(self, version):
        directory = self.work/version
        src = directory/'linux'
        (src/'kernel/time').mkdir(parents=True)
        (src/'Makefile').write_text(MAKEFILE)
        (src/'fixture.c').write_text('int sample(void) { return 42; }\n')
        (directory/'minimal.config').write_text('CONFIG_TEST_FIXTURE=y\n')
        (directory/'upstream.fingerprint').write_text('test-fixture\n')

    def test_clean_and_repeat_compile_native_objects_and_preserve_independent_version_trees(self):
        self.seed('7.3.7')
        self.lab.execute()
        self.lab.persist()
        report = json.loads((self.out/'report.json').read_text())
        repeats = [r for r in report['experiments'] if r['setting']=='reuse']
        self.assertEqual(len(repeats), 2)
        self.assertEqual({r['status'] for r in repeats}, {'PASS'})
        self.assertEqual({r['objects_reused'] for r in repeats}, {2})
        self.assertEqual({r['objects'] for r in report['experiments']}, {2})
        sample = (self.lab.obj/'init/main.o').read_bytes()
        self.assertGreater(len(sample), 100)
        self.assertEqual({r['sample_sha256'] for r in repeats}, {hashlib.sha256(sample).hexdigest()})
        self.assertEqual([r['setting'] for r in report['experiments']], ['clean','reuse','reuse','clean'])
        for r in report['experiments']:
            self.assertIn('fixture.c', (self.out/r['evidence']).read_text())
        self.seed('7.3.6')
        self.lab.switch('7.3.6')
        self.assertTrue((self.work/'7.3.7/linux/fixture.c').is_file())
        self.assertFalse((self.work/'7.3.6/linux').exists())
        skipped = self.lab.compile('7.3.6', self.lab.env, self.lab.limit+1)
        self.assertEqual(skipped['status'], 'SKIP')

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('ccache'), 'requires Linux and ccache')
    def test_private_cache_detects_corruption_preserves_object_and_propagates_compiler_failure(self):
        result = self.lab.phase('cache-integrity','private-corruption')
        self.assertEqual(result['status'], 'PASS')
        self.assertNotEqual(result['compiler_failure_exit_code'], 0)
        self.assertRegex(result['object_sha256'], '^[0-9a-f]{64}$')
        self.assertIn('deliberate_compiler_error', self.lab.log.read_text())
