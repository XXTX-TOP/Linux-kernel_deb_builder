"""Normalize a pair of fully booted compiler samples without inferring causality."""
import json
import sys
from pathlib import Path


def summarize(root):
    tests = []
    rows = []
    settings = {}
    for path in sorted(root.glob('*/sample.json')):
        sample = json.loads(path.read_text())
        folder = path.parent
        info = json.loads((folder/'build-info.json').read_text())
        config = dict(line.split('=', 1) for line in (folder/'kernel.config').read_text().splitlines() if line.startswith('CONFIG_'))
        if info['ccache'] is not None or info['qemu_boot_passed'] is not True:
            raise ValueError('Cold compiler measurements require an actual successful boot')
        sample.update(info)
        sample['linker'] = (folder/'linker.txt').read_text().splitlines()[0]
        links = [json.loads(line) for line in (folder/'links.jsonl').read_text().splitlines()]
        final_links = [r for r in links if r['output'] in ('vmlinux', 'vmlinux.unstripped') and r['exit'] == 0]
        if not final_links:
            raise ValueError('No measured vmlinux link')
        sample['vmlinux_link_seconds'] = sum(r['ns'] for r in final_links)/1e9
        sample['module_link_seconds_sum'] = sum(r['ns'] for r in links if r['output'].endswith('.ko') and r['exit'] == 0)/1e9
        rows.append(sample)
        settings[sample['setting']] = config
        tests.append(dict(name=sample['setting'], status='PASS', seconds=info['compile_seconds'],
                          detail=dict(linker=sample['linker'], vmlinux_link_seconds=sample['vmlinux_link_seconds'],
                                      package_seconds=info['package_seconds'], total_seconds=sample['total_seconds'])))
    if len(rows) != 2:
        raise ValueError('Expected exactly two full builds')
    for key in ('source', 'version', 'arch', 'profile', 'parallel_jobs', 'image', 'order', 'experiment', 'upstream_signer'):
        if rows[0][key] != rows[1][key]:
            raise ValueError(f'Incomparable samples: {key}')
    left, right = settings.values()
    delta = {k:[left.get(k),right.get(k)] for k in sorted(left.keys() | right.keys()) if left.get(k) != right.get(k)}
    a = rows[0]
    return dict(schema_version=1, suite='XOLT compiler comparison', arch=a['arch'], version=a['version'],
                profile=a['profile'], baseline=a['experiment'], environment=dict(image=a['image'],order=a['order'],cache='compiler cache disabled'),
                tests=tests, samples=rows, config_diff=delta)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    (root/'report.json').write_text(json.dumps(summarize(root), indent=2)+'\n')
