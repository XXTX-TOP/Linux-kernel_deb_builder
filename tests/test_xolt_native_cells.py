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

from test_native_lab_fixture import MAKEFILE

ROOT = Path(__file__).resolve().parents[1]
CELL = runpy.run_path(str(ROOT/'scripts/xolt/environment-cell.py'))['measure_build']
HOST = runpy.run_path(str(ROOT/'scripts/xolt/environment.py'))['main']


class XoltBenchmarks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache=self.root/'cache'
        self.cache.mkdir()
        self.config=self.root/'kernel.config'
        self.config.write_text('CONFIG_TEST_FIXTURE=y\n')
        self.source=self.root/'source'
        (self.source/'kernel/time').mkdir(parents=True)
        (self.source/'Makefile').write_text(MAKEFILE)
        # Both objects in the fixture are linked together by T13. Keep their symbols local.
        (self.source/'fixture.c').write_text('static int sample = 73; int *const pointer_to_sample __attribute__((weak)) = &sample;\n')

    @unittest.skipUnless(shutil.which('make') and shutil.which('cc'), 'requires a native C compiler and make')
    def test_actual_native_object_and_measurements_in_an_isolated_work_directory(self):
        binaries=self.root/'bin'
        binaries.mkdir()
        compiler = binaries/'gcc-14'
        compiler.write_text('#!/bin/sh\nexec cc "$@"\n')
        compiler.chmod(0o755)
        module=CELL.__globals__
        output=module['output']
        def platform_output(cmd):
            if sys.platform=='darwin' and cmd[0]=='stat':
                return subprocess.check_output(['stat','-f','%T',cmd[-1]],text=True).strip()
            return output(cmd)
        cases=[('T11','bind')]
        if sys.platform=='linux':
            cases.append(('T13','trixie'))
            if shutil.which('ccache'):
                cases += [('T10','ccache-cold'),('T10','ccache-warm')]
        for i,(suite,variant) in enumerate(cases):
            with self.subTest(suite=suite,variant=variant):
                work=self.root/f'work-{i}'
                evidence=self.root/f'evidence-{i}'
                evidence.mkdir()
                with patch.dict(os.environ,ARCH='amd64',JOBS='2',PATH=str(binaries)+os.pathsep+os.environ['PATH']), \
                        patch.dict(module,output=platform_output):
                    CELL(suite, variant, work, self.source, self.config, evidence, self.cache)
                report=json.loads((evidence/'result.json').read_text())
                self.assertTrue(report['official_timing'])
                self.assertEqual(report['status'],'PASS')
                self.assertGreater(report['seconds'],0)
                obj=work/'out/init/main.o'
                self.assertEqual(report['detail']['object_sha256'],hashlib.sha256(obj.read_bytes()).hexdigest())
                self.assertEqual(report['detail']['jobs'],2)
                if suite=='T13':
                    self.assertEqual(report['detail']['linked_sha256'],hashlib.sha256((work/'out/linked.o').read_bytes()).hexdigest())
                if suite=='T10':
                    self.assertTrue(any('hit' in line for line in report['detail']['cache_stats'].splitlines()))

    def test_interleaving_and_summary_require_every_successful_container_observation(self):
        for state in ('PASS','SKIP','ERROR','FAIL'):
            with self.subTest(state=state):
                calls=[]
                out=self.root/state
                def cell(args,suite,variant,rep,temp,jobs):
                    calls.append((variant,rep))
                    result=state if len(calls)==2 else 'PASS'
                    details=dict(object_sha256='a'*64,make_version='GNU Make '+variant)
                    return dict(status=result,seconds=1+rep if result=='PASS' else 0,
                                detail=details if result=='PASS' else 'incomplete sample')
                args=['environment','--repo',str(ROOT),'--inputs',str(self.root),'--source',str(self.source),
                      '--output',str(out),'--arch','amd64','--profile','minimal','--version','7.3.7','--image','local-fixture',
                      '--suite','T09','--repeat','2']
                with patch.dict(HOST.__globals__,cell=cell),patch.object(os,'sched_getaffinity',return_value={0,1},create=True), \
                        patch.object(sys,'argv',args),patch.object(subprocess,'check_output',return_value='fixture'):
                    failed=HOST()
                self.assertEqual(calls,[('bookworm',0),('trixie',0),('trixie',1),('bookworm',1)])
                report=json.loads((out/'report.json').read_text())
                self.assertEqual(report['tests'][0]['status'],state)
                self.assertEqual(failed,state in ('FAIL','ERROR'))
                expected={'bookworm':1.5,'trixie':1.5} if state=='PASS' else {}
                self.assertEqual(report['medians_seconds']['T09'],expected)
