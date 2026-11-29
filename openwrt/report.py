import json
import sys
from pathlib import Path

firmware, network = map(Path, sys.argv[1:3])
target, version, mode, outcome = sys.argv[3:]
network.mkdir(exist_ok=True)
info = json.loads((firmware / 'firmware.json').read_text()) if (firmware / 'firmware.json').exists() else {}
tests = [dict(name=mode, status='PASS' if outcome == 'success' else 'ERROR',
              seconds=None if mode == 'network-services' else info.get('seconds'), detail=info.get('device', target))]
if (network / 'passed.tsv').exists():
    for line in (network / 'passed.tsv').read_text().splitlines():
        name, seconds = line.split('\t')
        detail = ''
        if name.endswith(' throughput'):
            result = json.loads((network / (name.split()[0] + '.json')).read_text())['end']
            detail = f"{(result.get('sum_received') or result['sum'])['bits_per_second']/1e6:.2f} Mbit/s"
        tests.append(dict(name=name, status='PASS', seconds=int(seconds), detail=detail))
if (network / 'feature-tests.tsv').exists():
    for line in (network / 'feature-tests.tsv').read_text().splitlines():
        name, status, seconds, detail = line.split('\t', 3)
        if status not in ('PASS', 'SKIP', 'FAIL', 'ERROR'):
            raise ValueError(f'Invalid lab result {status!r}')
        tests.append(dict(name=name, status=status, seconds=int(seconds), detail=detail))
if mode in ('full', 'imagebuilder', 'network-services'):
    virtual = target in ('x86/64', 'armsr/armv8')
    tests.append(dict(name='QEMU network validation', status=('PASS' if (network / 'network-complete').exists()
                      else 'ERROR') if virtual else 'SKIP', detail='Isolated LAN/WAN' if virtual else 'Physical board required'))
(network / 'report.json').write_text(json.dumps(dict(schema_version=1, suite='ImmortalWrt' if info.get('distribution') == 'immortalwrt' else 'OpenWrt', arch=target,
    version=version, profile=info.get('edition'), environment='GitHub hosted x86_64', tests=tests), indent=2)+'\n')
