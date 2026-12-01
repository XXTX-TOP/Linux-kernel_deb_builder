import base64
import contextlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT/'scripts/xao'), *sys.path]):
    schedule = importlib.import_module('schedule')
    store = importlib.import_module('store')


class QueueAPI:
    def __init__(self):
        self.head = None
        self.blob = None
        self.dispatches = []
        self.messages = []
        self.url = 'https://github.com/test/repository/actions/runs/19'

    def __call__(self, path, body=None, *, method=None):
        if path == '/git/matching-refs/heads/xao-state':
            return [dict(ref='refs/heads/xao-state', object={'sha':self.head})] if self.head else []
        if path == '/git/trees':
            self.blob = body['tree'][0]['content'].encode()
            return {'sha': 'c'*40}
        if path == '/git/commits':
            assert body['parents'] == ([self.head] if self.head else [])
            self.messages.append(body['message'])
            return {'sha': str(len(self.messages)).zfill(40)}
        if path.startswith('/git/refs'):
            if self.head:
                assert method == 'PATCH' and body['force'] is False
            self.head = body['sha']
            return {}
        if path == '/contents/queue.json?ref='+str(self.head):
            return dict(encoding='base64', content=base64.b64encode(self.blob))
        responses = {
            '': dict(id=8, default_branch='triple'),
            '/actions/runs?status=in_progress&per_page=100': dict(total_count=0, workflow_runs=[]),
            '/actions/runs/19': dict(status='completed', conclusion='success', head_sha='d'*40),
        }
        if path == '/actions/workflows/immortalwrt.yml/dispatches':
            self.dispatches.append(body)
            return dict(workflow_run_id=19, html_url=self.url)
        return responses[path]


class QueueDispatch(unittest.TestCase):
    def test_repeated_request_is_saved_once_dispatched_once_and_reconciled(self):
        api = QueueAPI()
        git_tree = subprocess.check_output
        def recipe(command):
            self.assertEqual(command[:2], ['git','ls-tree'])
            return git_tree(['git','-C',str(ROOT),*command[1:]])
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), \
                patch.dict(os.environ, GITHUB_SHA='a'*40, GITHUB_REF_NAME='triple', GITHUB_RUN_ID='11',
                           GITHUB_STEP_SUMMARY=str(Path(tmp)/'summary'), XAO_EVENT='immortalwrt-updated', XAO_PAYLOAD='{}'), \
                patch.object(schedule, 'REPOSITORY', 'test/repository'), patch.object(schedule, 'repo', api), \
                patch.object(store, 'repo', api), patch.object(schedule.subprocess, 'check_output', side_effect=recipe):
            schedule.main()
            first = json.loads(Path('xao-receipt.json').read_text())
            row, = first['requests'].values()
            self.assertEqual((first['action'], row['status'], row['run_id']), ('queued','submitted',19))
            self.assertEqual(api.dispatches, [dict(ref='triple', inputs=dict(mode='all',device='generic',xao_key=row['key']))])
            self.assertLess(next(i for i,msg in enumerate(api.messages) if 'reserve request' in msg),
                            next(i for i,msg in enumerate(api.messages) if 'record dispatched run' in msg))
            schedule.main()
            second = json.loads(Path('xao-receipt.json').read_text())
            result, = second['requests'].values()
            self.assertEqual((second['action'], result['status'], result['duplicate_count']), ('duplicate','completed',1))
            self.assertEqual(result['run_commit'], 'd'*40)
            self.assertEqual(len(api.dispatches), 1)
            self.assertIn(api.url, Path('summary').read_text())

    def test_qualified_events_require_signed_release_and_current_platform_inputs(self):
        tag = 'kernel-v7.3.7-r1138'
        data = {'draft':False, 'prerelease':False,'tag_name':tag,'assets':[
            {'name':n,'state':'uploaded'} for n in ('SHA256SUMS','SHA256SUMS.sig','InRelease')]}
        with patch.object(schedule, 'repo', return_value=data):
            self.assertEqual(schedule.task('release-verified', {'tag':tag}, {})[1], {'tag':tag})
            data['assets'].pop()
            with self.assertRaisesRegex(ValueError, 'signed'):
                schedule.task('release-verified', {'tag':tag}, {})
        with patch.object(schedule, 'upstream', return_value='7.3.7'):
            for event, workflow in [('toolchain-benchmark','xolt-environment.yml'),('cross-validation','cross-kernel.yml')]:
                target, inputs, _, slots, _ = schedule.task(event, {}, {})
                self.assertEqual((target, inputs['architecture'], inputs['version'], slots), (workflow,'all','7.3.7',2))
        target, inputs, _, _, _ = schedule.task('openwrt-updated', {'target':'armsr/armv8'}, {})
        self.assertEqual((target, inputs['target']), ('openwrt-build.yml','armsr/armv8'))
        with self.assertRaisesRegex(ValueError,'Unsupported OpenWrt'):
            schedule.task('openwrt-updated', {'target':'unknown'}, {})
