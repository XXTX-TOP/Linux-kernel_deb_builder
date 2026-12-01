"""Check the full selection chain from native producer and archive to qualified image."""
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
XOLT = ROOT/'scripts/xolt'
REPO = 'owner/project'
RUN = 21
ARCH = 'arm64'
VERSION = '7.3.7'
IMAGE = 'ghcr.io/owner/project-xolt-clang@sha256:'+'b'*64


def archive(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for name,val in files.items():
            z.writestr(name,val)
    return out.getvalue()


class SourceChain(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        self.meta=dict(id=1,default_branch='triple')
        self.source=dict(id=RUN,head_sha=self.sha,run_attempt=1,path='.github/workflows/xolt-source.yml',
                         workflow_id=8,event='workflow_dispatch',status='completed',conclusion='success',repository=self.meta,
                         head_repository=self.meta,head_branch='triple',html_url=f'https://github.com/{REPO}/actions/runs/{RUN}')
        self.report=dict(suite='xolt-source',component='clang',optimization='pgo',arch=ARCH,version=VERSION,
                         commit=self.sha,source_commit=self.sha,image=IMAGE,profile='generic',status='PASS')
        self.item=dict(name='lab-report-xolt-source-clang-arm64',id=30,expired=False,
                       workflow_run=dict(id=RUN,head_sha=self.sha,repository_id=1,head_repository_id=1))
        self.jobs=[dict(name='candidate',conclusion='success',steps=[dict(name='Build signed upstream sources and test the candidate image',conclusion='success')]),
                   dict(name='plan',id=3,conclusion='success'),dict(name='promote',conclusion='success'),
                   dict(name='train',conclusion='success',steps=[dict(name='Compile instrumented Clang and train it against the verified Linux source',
                                                                    conclusion='success')])]
        self.enterContext(patch.dict(os.environ, GITHUB_REPOSITORY=REPO,GITHUB_SHA=self.sha))
        self.capture = subprocess.check_output

    def routes(self, base, query):
        routes={
            '':self.meta, '/actions/workflows/xolt-source.yml':{'id':8}, f'/actions/runs/{RUN}':self.source,
            f'/compare/{self.sha}...{self.sha}?per_page=1':{'status':'identical'},
            f'/actions/runs/{RUN}/attempts/1/jobs?per_page=100':{'jobs':self.jobs},
            f'/actions/runs/{RUN}/artifacts?per_page=100':{'artifacts':[self.item]}}
        if query.startswith('/contents/'):
            path=query.removeprefix('/contents/').split('?ref=')[0]
            return {'sha':self.capture(['git','rev-parse','HEAD:'+path],cwd=ROOT,text=True).strip()}
        return routes[query]

    def stage(self,data):
        self.item.update(size_in_bytes=len(data),digest='sha256:'+hashlib.sha256(data).hexdigest())
        execute=subprocess.run
        def download(cmd,**kwargs):
            if cmd[0]=='gh':
                self.assertEqual(cmd[-1],f'repos/{REPO}/actions/artifacts/30/zip')
                kwargs['stdout'].write(data)
                return subprocess.CompletedProcess(cmd,0)
            return execute(cmd,**kwargs)
        return download

    def test_candidate_recovery_requires_the_source_producer_and_original_report_bytes(self):
        recover=runpy.run_path(str(XOLT/'source-recover.py'))['recover']
        data=archive({'report.json':json.dumps(self.report)})
        with patch.dict(recover.__globals__,api=self.routes),patch.object(subprocess,'run',side_effect=self.stage(data)):
            self.assertEqual(recover(RUN,'clang','pgo',ARCH,VERSION), {'image':IMAGE,'source_commit':self.sha})
            self.item['digest']='sha256:'+'0'*64
            with self.assertRaisesRegex(ValueError,'SHA-256'):
                recover(RUN,'clang','pgo',ARCH,VERSION)
            self.item['workflow_run']['head_repository_id']=42
            with self.assertRaisesRegex(ValueError,'bounded source'):
                recover(RUN,'clang','pgo',ARCH,VERSION)

    def test_training_profile_recovery_binds_ancestor_recipe_and_profile_hash(self):
        recover=runpy.run_path(str(XOLT/'source-profile.py'))['recover']
        self.item['name']='xolt-compiler-profile-arm64'
        expected=dict(schema_version=1,arch=ARCH,version=VERSION,source_commit=self.sha,source_run_id=RUN)
        files={'training-info.json':json.dumps(expected).encode(),'profile.txt':b'test-runs','kernel.profdata':b'local-profile-fixture'}
        files['SHA256SUMS']=''.join(hashlib.sha256(content).hexdigest()+'  '+name+'\n' for name,content in files.items()).encode()
        out=self.root/'profile'
        with patch.dict(recover.__globals__,api=self.routes),patch.object(subprocess,'run',side_effect=self.stage(archive(files))):
            recover(RUN,ARCH,VERSION,out)
            proof=json.loads((out/'reuse.json').read_text())
            self.assertEqual((proof['source_commit'],proof['original_artifact_id'],proof['original_artifact_digest']),
                             (self.sha,30,self.item['digest']))
            self.assertEqual(proof['profdata_sha256'],hashlib.sha256((out/'kernel.profdata').read_bytes()).hexdigest())
            self.item['workflow_run']['head_repository_id']=42
            with self.assertRaisesRegex(ValueError,'single bounded training'):
                recover(RUN,ARCH,VERSION,self.root/'foreign')

    def test_promoted_image_requires_complete_unique_cases_and_original_attestation_attempt(self):
        qualify=runpy.run_path(str(XOLT/'qualified.py'))['qualify']
        self.report['tests']=[dict(name=n,status='PASS') for n in qualify.__globals__['REQUIRED']]
        self.item.update(size_in_bytes=42,digest='sha256:'+'0'*64)
        out=self.root/'validated'
        out.mkdir()
        def get(*args):
            endpoint=args[-1].removeprefix('repos/'+REPO)
            value=self.routes('repos/'+REPO,endpoint)
            return [value] if '--slurp' in args else value
        attempt_url=self.source['html_url']+'/attempts/1'
        claim={'verificationResult':{'statement':{'predicate':{'runDetails':{'metadata':{'invocationId':attempt_url}}}}}}
        execute=subprocess.run
        def command(cmd,**kwargs):
            if cmd[0]=='git':
                return execute(cmd,**kwargs)
            if cmd[0]=='gh':
                self.assertIn('oci://'+IMAGE,cmd)
                self.assertIn('--deny-self-hosted-runners',cmd)
                kwargs['stdout'].write(json.dumps([claim]))
            else:
                self.assertEqual(cmd[:3],['bash','scripts/trusted-artifact.sh','unzip'])
                (out/'report.json').write_text(json.dumps(self.report))
            return subprocess.CompletedProcess(cmd,0)
        with patch.dict(qualify.__globals__,get=get),patch.object(subprocess,'run',side_effect=command):
            self.assertEqual(qualify(REPO,RUN,out,ARCH,'clang'),IMAGE)
            claim['verificationResult']['statement']['predicate']['runDetails']['metadata']['invocationId']=attempt_url+'0'
            with self.assertRaisesRegex(ValueError,'different workflow run or attempt'):
                qualify(REPO,RUN,out,ARCH,'clang')
            self.report['tests'].insert(0,dict(name='full-native-kernel',status='FAIL'))
            with self.assertRaisesRegex(ValueError,'Incomplete toolchain validation'):
                qualify(REPO,RUN,out,ARCH,'clang')
