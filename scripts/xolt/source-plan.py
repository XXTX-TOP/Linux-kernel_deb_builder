#!/usr/bin/env python3
"""Select supported native source optimizations and the exact upstream components."""
import argparse
import json
from pathlib import Path

LOCK = json.loads(Path(__file__).with_name('source-lock.json').read_text())
OPTIONS = {
    'gcc': ('standard', 'pgo', 'lto', 'pgo-lto'),
    'clang': ('standard', 'pgo', 'lto', 'pgo-lto', 'pgo-lto-bolt'),
    'binutils': ('standard',),
}


def plan(component, arch, optimization):
    if component not in OPTIONS or arch not in ('amd64', 'arm64'):
        raise ValueError('Expected a native source component and architecture')
    options = OPTIONS[component]
    if optimization == 'default':
        optimization = options[-1]
    if optimization not in options:
        raise ValueError(f'{component} supports {options}')
    sources = {'gcc': ['gcc', 'binutils'], 'clang': ['llvm', 'tc-build'], 'binutils': ['binutils']}[component]
    return dict(component=component, arch=arch, optimization=optimization, compiler='clang' if component == 'clang' else 'gcc',
                training=component == 'clang' and 'pgo' in optimization, sources=sources,
                release=LOCK[sources[0]]['version'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('component')
    p.add_argument('arch')
    p.add_argument('optimization')
    a = p.parse_args()
    try:
        print(json.dumps(plan(a.component, a.arch, a.optimization)))
    except ValueError as error:
        p.error(str(error))
