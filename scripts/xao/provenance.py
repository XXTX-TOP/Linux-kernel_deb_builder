"""Bind content and source evidence to exact GitHub Actions upload and job identities."""
import hashlib
import json
import os
import re
from pathlib import Path
from github_api import REPOSITORY, repo


def asset(row, run_id, head, expected, artifact_id, repo_id):
    digest='sha256:'+expected.removeprefix('sha256:')
    source=row['workflow_run']
    if (row['id']!=artifact_id or source['id']!=run_id or source['head_sha']!=head or
        source['repository_id']!=repo_id or source['head_repository_id']!=repo_id or row['expired'] or
        not re.fullmatch(r'sha256:[0-9a-f]{64}',digest) or row['digest']!=digest):
        raise ValueError('Artifact origin or digest mismatch')
    return dict(id=artifact_id, digest=digest, name=row['name'], size=row['size_in_bytes'],
                url=f'https://github.com/{REPOSITORY}/actions/runs/{run_id}/artifacts/{artifact_id}')


def main():
    bundle=Path('bundle')
    info=json.loads((bundle/'build-info.json').read_text())
    run=int(os.environ['GITHUB_RUN_ID'])
    attempt=int(os.environ['GITHUB_RUN_ATTEMPT'])
    head=os.environ['GITHUB_SHA']
    source_repo=repo('')
    jobs={}
    for stage in ('compile','validate'):
        job=repo('/actions/jobs/'+str(int(os.environ[stage.upper()+'_JOB'])))
        if job['run_id']!=run or job['head_sha']!=head or not 0<job['run_attempt']<=attempt:
            raise ValueError('Unexpected source job')
        jobs[stage]=dict(id=job['id'],attempt=job['run_attempt'],url=job['html_url'])
    assets={}
    for prefix in ('raw','validated'):
        ident=int(os.environ[prefix.upper()+'_ID'])
        digest=os.environ[prefix.upper()+'_DIGEST']
        assets[prefix]=asset(repo('/actions/artifacts/'+str(ident)),run,head,digest,ident,source_repo['id'])
    read=lambda name: json.loads((bundle/name).read_text()) if (bundle/name).is_file() else None  # noqa: E731
    cfg=hashlib.sha256((bundle/'kernel.config').read_bytes()).hexdigest()
    output=dict(schema_version=1,repository=REPOSITORY,workflow_commit=os.environ['WORKFLOW_COMMIT'],
                run_commit=head,run_id=run,run_attempt=attempt,jobs=jobs,artifacts=assets,
                build_commit=info['commit'],arch=info['arch'],version=info['version'],profile=info['profile'],
                config_sha256=cfg,source_url=info['source'],source_signer=info['upstream_signer'],
                upstream=read('upstream-source.json'),compiler=info['compiler'],toolchain=read('toolchain-provenance.json'),
                toolchain_image=info.get('toolchain_image'),qemu_boot=info['qemu_boot_passed'],
                installed=info['compatibility_passed'],reused_from=(bundle/'reused-from.txt').read_text().strip()
                if (bundle/'reused-from.txt').exists() else None)
    Path('build-provenance.json').write_text(json.dumps(output,indent=2)+'\n')


if __name__=='__main__':
    main()
