from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
XAO = ROOT/'scripts/xao'


def load(script):
    with patch.object(sys,'path',[str(XAO),*sys.path]):
        return runpy.run_path(str(XAO/script))['main']


class ActionsEvidence(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.meta = dict(id=1,full_name='owner/project',default_branch='triple')
        self.source = dict(id=10,path='.github/workflows/ci.yml',head_sha='a'*40,head_repository=self.meta,
            repository=self.meta,head_branch='triple',event='push',status='completed',run_attempt=2,conclusion='success',
            created_at='2026-11-30T00:00:00Z')
        self.enterContext(patch.dict(os.environ,GITHUB_REPOSITORY=self.meta['full_name'], GITHUB_RUN_ID='50',DEFAULT_BRANCH='triple'))

    def test_analytics_joins_retry_receipt_to_automatic_second_attempt_and_counts_only_live_bytes(self):
        from types import SimpleNamespace
        main = load('analytics.py')
        summarize = main.__globals__['summarize']
        retry = dict(source_run_id=10,failed_attempt=1,doctor_run_id=20,workflow=self.source['path'],commit=self.source['head_sha'])
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,'w') as z:
            z.writestr('automatic-retry.json',json.dumps(retry))
        data=archive.getvalue()
        row=dict(id=3,name='xao-auto-retry-10-20-1',expired=False,size_in_bytes=len(data),digest='sha256:'+hashlib.sha256(data).hexdigest(),
                 expires_at=(datetime.now(timezone.utc)+timedelta(days=4)).isoformat(),workflow_run=dict(id=20,head_branch='triple',
                 repository_id=1,head_repository_id=1,head_sha='b'*40))
        job=dict(runner_id=3,started_at='2026-11-30T00:00:01Z',completed_at='2026-11-30T00:00:13Z',
                 status='completed',conclusion='success')
        responses = {
            '':self.meta,'/actions/runs?branch=triple&per_page=60':{'workflow_runs':[self.source, dict(self.source,head_repository={'id':2})]},
            '/actions/runs/10/attempts/2/jobs?per_page=100':dict(jobs=[job],total_count=1),
            '/actions/runs/10/attempts/1':{'conclusion':'failure'},'/actions/artifacts?per_page=100&page=1':{'artifacts':[row,dict(row,expired=True)]},
            '/actions/runs/20/attempts/1':dict(path='.github/workflows/actions-doctor.yml',event='workflow_run',head_sha='b'*40,conclusion='success'),
            '/actions/runs/10':self.source,'/actions/runs/10/attempts/2':dict(self.source,triggering_actor={'login':'github-actions[bot]'}),
            '/actions/cache/usage':{'active_caches_size_in_bytes':9},
        }
        output=self.root/'report.json'
        with patch.dict(main.__globals__,repo=responses.__getitem__,Queue=lambda:SimpleNamespace(rows={})), \
                patch.dict(summarize.__globals__,repo=responses.__getitem__), \
                patch.object(subprocess,'check_output',return_value=data),patch.object(sys,'argv',['analytics','--output',str(output)]):
            main()
            report=json.loads(output.read_text())
            self.assertEqual((report['runs'],report['runner_seconds'],report['retry_success']), (1,12,1))
            self.assertEqual(report['automatic_recovery'], {'recovered':1,'failed':0,'unresolved':0})
            self.assertEqual((report['artifact_bytes'],report['live_artifacts'],report['expiring_7days']), (len(data),1,1))
            row['digest']='sha256:'+'0'*64
            with self.assertRaisesRegex(ValueError,'receipt digest mismatch'):
                main()

    def test_cache_apply_rechecks_current_pr_activity_and_cache_identity(self):
        main = load('cache-inventory.py')
        stamp=(datetime.now(timezone.utc)-timedelta(days=20)).isoformat()
        old=dict(id=5,ref='refs/pull/7/merge',key='obj-v2-amd64',size_in_bytes=20,created_at=stamp,last_accessed_at=stamp)
        stable=dict(old,id=6,ref='refs/heads/triple',size_in_bytes=25)
        output=self.root/'cache.json'
        for apply, active, refreshed, want in [(False,False,False,[]),(True,True,False,[]),(True,False,True,[]),(True,False,False,[5])]:
            with self.subTest(apply=apply,active=active,refreshed=refreshed):
                deletes=[]
                checks=[]
                def repo(url, *,method=None):
                    parsed=urlsplit(url)
                    query=parse_qs(parsed.query)
                    if method=='DELETE':
                        self.assertEqual(parsed.path,'/actions/caches/5')
                        deletes.append(5)
                        return {}
                    if parsed.path=='/actions/caches':
                        return {'actions_caches': ([dict(old,last_accessed_at=datetime.now(timezone.utc).isoformat()) if refreshed else old]
                                                  if 'key' in query else [old,stable])}
                    if parsed.path=='/pulls/7':
                        return dict(state='closed',head={'sha':'f'*40})
                    self.assertEqual(parsed.path,'/actions/runs')
                    checks.append(1)
                    return {'workflow_runs':[{'status':'queued'}] if active and len(checks)>1 else []}
                args=['cache-inventory','--output',str(output)]+(['--apply'] if apply else [])
                with patch.dict(main.__globals__,repo=repo),patch.object(sys,'argv',args):
                    main()
                report=json.loads(output.read_text())
                self.assertEqual((report['count'],report['bytes'],report['candidates']), (2,45,[5]))
                self.assertEqual(report['deleted'], want)
                self.assertEqual(deletes, want)

    def test_doctor_reads_only_failed_step_window_and_emits_reproducible_job_link(self):
        main=load('doctor.py')
        begin='2026-11-30T00:00:00Z'
        end='2026-11-30T00:01:00Z'
        source=dict(self.source,run_attempt=1,conclusion='failure')
        job=dict(id=21,name='check',conclusion='failure',steps=[dict(name='Install locked Python analysis tools',conclusion='failure',
                                                                     started_at=begin,completed_at=end)])
        routes={'repos/owner/project/actions/runs/10':source,
                'repos/owner/project/actions/runs/10/attempts/1/jobs?per_page=100&page=1':{'jobs':[job]}}
        report=self.root/'report.json'
        summary=self.root/'summary'
        outputs=self.root/'outputs'
        def gh_or_curl(cmd,**kw):
            if cmd[0]=='gh':
                return subprocess.CompletedProcess(cmd,0,stdout=json.dumps(routes[cmd[2]]).encode())
            self.assertEqual(cmd[0],'curl')
            self.assertTrue(cmd[-1].endswith('/actions/jobs/21/logs'))
            kw['stdout'].write(b'2026-11-29T00:00:00.001Z fatal error: out of scope\n'
                               b'2026-11-30T00:00:12.001Z Failed to fetch https://archive.ubuntu.com/ HTTP 503\n'
                               b'2026-11-30T00:02:00.001Z fatal error: too late\n')
            return subprocess.CompletedProcess(cmd,0)
        with patch.dict(os.environ,GH_TOKEN='test',GITHUB_OUTPUT=str(outputs),GITHUB_STEP_SUMMARY=str(summary)), \
                patch.object(subprocess,'run',side_effect=gh_or_curl), patch.object(sys,'argv',['doctor','diagnose','10',str(report)]):
            main()
        row=json.loads(report.read_text())
        self.assertEqual(row['jobs'][0]['category'],'apt-network')
        self.assertEqual(row['retry_job_id'],21)
        self.assertIn('/actions/runs/10/job/21',summary.read_text())
        self.assertIn('eligible=true',outputs.read_text())

    def test_pr_patch_input_bytes_must_match_the_immutable_git_blob(self):
        import base64
        main=load('patch-inputs.py')
        patch_data=(ROOT/'tests/fixtures/kernel-doc-example.patch').read_bytes()
        sha=hashlib.sha1(f'blob {len(patch_data)}\0'.encode()+patch_data,usedforsecurity=False).hexdigest()
        listing=[[dict(filename='patch.d/doc.patch',sha=sha,status='added'),dict(filename='readme.md',status='modified')]]
        for number, data, declared, error in [(1,patch_data,len(patch_data),None),(2,patch_data[::-1],len(patch_data),'Git blob'),
                                               (3,patch_data,len(patch_data)-1,'Git blob')]:
            out=self.root/str(number)
            blob=dict(sha=sha,encoding='base64',size=declared,content=base64.encodebytes(data).decode())
            inputs=[json.dumps(listing).encode(),json.dumps(blob).encode()]
            with patch.object(subprocess,'check_output',side_effect=inputs),patch.object(sys,'argv',['patch','owner/project',str(out),'--pr','1']):
                if error:
                    with self.assertRaisesRegex(ValueError,error):
                        main()
                    self.assertFalse((out/'doc.patch').exists())
                else:
                    main()
                    self.assertEqual((out/'doc.patch').read_bytes(),patch_data)
        with patch.object(sys,'argv',['patch','owner/project',str(self.root/'zero'),'--pr','0']):
            with self.assertRaisesRegex(ValueError,'PR reference'):
                main()

    def test_retention_preserves_exact_bytes_and_discards_digest_mismatch(self):
        main=load('retention.py')
        raw=b'preserve this original evidence'
        run=dict(self.source,path='.github/workflows/openwrt-release.yml')
        artifact=dict(id=19,name='sysupgrade-test',size_in_bytes=len(raw),expired=False,digest='sha256:'+hashlib.sha256(raw).hexdigest(),
                      expires_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
                      workflow_run=dict(id=10,head_sha=run['head_sha'],repository_id=1,head_repository_id=1,head_branch='triple'))
        routes={'':self.meta,'/actions/artifacts?per_page=100&page=1':{'artifacts':[artifact,dict(artifact,name='unrelated')]},
                '/actions/runs/10':run}
        for case in ('valid','corrupt'):
            out=self.root/case
            def transfer(url, file, **kwargs):
                self.assertTrue(url.endswith('/actions/artifacts/19/zip'))
                file.write(raw if case=='valid' else b'truncated')
            with patch.dict(main.__globals__,repo=routes.__getitem__,download_artifact=transfer), \
                    patch.object(sys,'argv',['retention','--output',str(out)]):
                if case=='corrupt':
                    with self.assertRaisesRegex(ValueError,'differs'):
                        main()
                    self.assertFalse((out/'19.zip').exists())
                else:
                    main()
                    result=json.loads((out/'retention.json').read_text())
                    self.assertEqual((result['candidates'],result['preserved'][0]['id']), (1,19))
                    self.assertEqual((out/'19.zip').read_bytes(),raw)
