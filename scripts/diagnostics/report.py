import json
import os
import runpy
import sys
from pathlib import Path

out = Path('lab-output')
out.mkdir(exist_ok=True)
mode, outcome = sys.argv[1:]
elapsed = int(os.environ['ELAPSED'])
tests = [dict(name=mode + (' source checks' if mode=='static' else ' diagnostic kernel'),
              status='PASS' if outcome=='success' else 'ERROR', seconds=elapsed,
              detail={'kcov':'KCOV compiled into tested kernel; this job does not measure syscall coverage.',
                      'static':'Sparse and Smatch checker invocations; diagnostics are retained in the logs.',
                      'gcov':'LLVM coverage counters from UML and exported LCOV lines'}.get(mode,'Instrumented KUnit run'))]
if (out/'kunit.json').exists():
    cases = runpy.run_path('scripts/lab/kunit-report.py')['cases']
    tests.extend(cases(json.loads((out/'kunit.json').read_text()), []))
(out/'report.json').write_text(json.dumps(dict(schema_version=1, suite='Kernel diagnostics', arch='amd64',
    version=os.environ.get('VERSION'), profile=mode, environment='UML' if mode in ('gcov','kcov') else
    ('x86_64 QEMU' if mode!='static' else 'GCC, Sparse and Smatch'), tests=tests), indent=2)+'\n')
