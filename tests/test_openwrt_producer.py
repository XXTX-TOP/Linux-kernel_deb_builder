from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

SELECT = runpy.run_path(str(Path(__file__).resolve().parents[1]/'openwrt/producer-records.py'))['select']


class FirmwareEvidenceTests(unittest.TestCase):
    def test_only_unique_same_run_firmware_and_network_artifacts_are_accepted(self):
        project = {'id':1,'default_branch':'triple'}
        run = dict(id=10, workflow_id=5, path='.github/workflows/openwrt-build.yml', repository=project,
                   head_repository=project, head_sha='1'*40, head_branch='triple', event='workflow_dispatch',
                   status='completed',conclusion='success')
        source = dict(id=10,head_sha=run['head_sha'],repository_id=1,head_repository_id=1)
        firm = dict(id=2,name='openwrt-firmware',workflow_run=source,size_in_bytes=15,expired=False,digest='sha256:'+'a'*64)
        lab = dict(firm,id=3,name='lab-report-openwrt')
        api = SELECT.__globals__
        for rows,ok in [([firm,lab],True),([firm,lab,firm],False),([firm],False),
                        ([firm,dict(lab,workflow_run=dict(source,head_repository_id=2))],False)]:
            with patch.dict(api, api=unittest.mock.Mock(side_effect=[project,{'id':5},run,{'artifacts':rows}])):
                if ok:
                    self.assertEqual(SELECT('test/repo',10)['artifacts']['firmware']['id'],2)
                else:
                    with self.assertRaises(ValueError):
                        SELECT('test/repo',10)
