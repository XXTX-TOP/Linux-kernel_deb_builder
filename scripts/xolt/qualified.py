"""Select a prior XOLT toolchain only after its suite, artifact and OCI attestation agree."""
import argparse
import json
import re
import subprocess
from pathlib import Path

WORKFLOW = '.github/workflows/xolt-source.yml'
REQUIRED = {'candidate-compiler-selftest','full-native-kernel','Debian-packaging','packaged-kernel-QEMU-boot',
            'Debian-and-Ubuntu-package-lifecycle'}


def identity(info, repository, commit, arch, component):
    base = f'ghcr.io/{repository.lower()}-xolt-{component}@sha256:'
    image = info.get('image', '')
    if (info.get('suite') != 'xolt-source' or info.get('commit') != commit or info.get('arch') != arch
        or info.get('component') != component or info.get('status') != 'PASS' or info.get('profile') != 'generic'
        or not re.fullmatch(re.escape(base)+r'[a-f0-9]{64}', image)):
        raise ValueError('Qualified toolchain identity mismatch')
    tests = {r['name']:r['status'] for r in info['tests']}
    if len(tests) != len(info['tests']) or any(tests.get(k) != 'PASS' for k in REQUIRED):
        raise ValueError('Incomplete toolchain validation')
    return image


def signing_run(verified, expected):
    return any(record.get('verificationResult', {}).get('statement', {}).get('predicate', {})
               .get('runDetails', {}).get('metadata', {}).get('invocationId') == expected for record in verified)


def get(*args):
    return json.loads(subprocess.check_output(['gh','api',*args]))


def qualify(repository, run, dest, arch, component):
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', repository) or run <= 0:
        raise ValueError('Invalid build reference')
    api = 'repos/'+repository
    repo = get(api)
    meta = get(f'{api}/actions/runs/{run}')
    branch = repo['default_branch']
    workflow = get(api+'/actions/workflows/xolt-source.yml')
    if (meta['workflow_id'] != workflow['id'] or meta['path'] != WORKFLOW or meta['id'] != run
        or meta['event'] != 'workflow_dispatch' or meta['status'] != 'completed' or meta['conclusion'] != 'success'
        or meta['repository']['id'] != repo['id'] or meta['head_repository']['id'] != repo['id'] or meta['head_branch'] != branch):
        raise ValueError('Toolchain must come from a successful default-branch source qualification run')
    sha = meta['head_sha']
    if not re.fullmatch(r'[a-f0-9]{40}', sha):
        raise ValueError('Invalid source SHA')
    subprocess.run(['git','merge-base','--is-ancestor',sha,'HEAD'], check=True)
    jobs = get(f"{api}/actions/runs/{run}/attempts/{meta['run_attempt']}/jobs?per_page=100")['jobs']
    if not any(j['name'] == 'promote' and j['conclusion'] == 'success' for j in jobs):
        raise ValueError('No successful promotion in this workflow attempt')
    pages = get('--paginate','--slurp',f'{api}/actions/runs/{run}/artifacts?per_page=100')
    artifacts = [a for page in pages for a in page['artifacts'] if a['name']==f'lab-report-xolt-source-{component}-{arch}'
                 and not a['expired'] and a['workflow_run']['id']==run and a['workflow_run']['head_sha']==sha
                 and a['workflow_run'].get('repository_id') == repo['id']
                 and a['workflow_run'].get('head_repository_id') == repo['id']
                 and 0 < a['size_in_bytes'] <= 256*1024**2]
    if len(artifacts) != 1:
        raise ValueError('No unique current toolchain qualification artifact')
    a = artifacts[0]
    subprocess.run(['bash','scripts/trusted-artifact.sh','unzip',str(a['id']),a['digest'],dest],check=True)
    info = json.loads((dest/'report.json').read_text())
    image = identity(info, repository, sha, arch, component)
    source_sha = info.get('source_commit', sha)
    if not isinstance(source_sha, str) or not re.fullmatch('[a-f0-9]{40}', source_sha):
        raise ValueError('Invalid source build commit')
    subprocess.run(['git', 'merge-base', '--is-ancestor', source_sha, sha], check=True)
    with (dest/'attestation.json').open('w') as evidence:
        subprocess.run(['gh','attestation','verify','oci://'+image,'--repo',repository,'--signer-workflow',repository+'/'+WORKFLOW,
                        '--source-ref','refs/heads/'+branch,'--source-digest',sha,'--deny-self-hosted-runners','--format','json'],
                       stdout=evidence,check=True)
    expected = f"{meta['html_url']}/attempts/{meta['run_attempt']}"
    if not signing_run(json.loads((dest/'attestation.json').read_text()), expected):
        raise ValueError('Verified OCI attestation belongs to a different workflow run or attempt')
    return image


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository')
    p.add_argument('run',type=int)
    p.add_argument('out',type=Path)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('component',choices=('clang','gcc','binutils'))
    options=p.parse_args()
    print(qualify(options.repository,options.run,options.out,options.arch,options.component))
