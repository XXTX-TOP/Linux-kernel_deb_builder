import importlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'scripts/xao'), *sys.path]):
    scheduler = importlib.import_module('schedule')


class SchedulerTests(unittest.TestCase):
    def test_event_boundary_and_priority(self):
        with patch.object(scheduler, 'upstream', return_value='7.3.6'):
            custom = scheduler.task('custom-kernel', dict(version='7.3.6', architecture='arm64'), {})
            self.assertEqual(custom[2:4], (3, 1))
            self.assertFalse(custom[1]['publish'])
            for data in ({'version':'7.3.6','ref':'untrusted'}, {'version':'7.3.6','profile':'../../files'}):
                with self.assertRaises(ValueError):
                    scheduler.task('custom-kernel', data, {})
        with self.assertRaises(ValueError):
            scheduler.task('malicious', {}, {})

    def test_digest_changes_with_real_inputs(self):
        a = scheduler.request_key('build.yml', {'a':1,'b':2}, 'stable', 'abcd')
        self.assertEqual(a,scheduler.request_key('build.yml', {'b':2,'a':1}, 'stable', 'abcd'))
        self.assertNotEqual(a,scheduler.request_key('build.yml', {'a':1,'b':2}, 'stable', 'ef00'))

    def test_dispatch_is_reserved_before_transport_and_recovers_by_exact_key(self):
        queue=Mock()
        row=dict(key='1234',workflow='build.yml',inputs={},status='queued')
        with patch.object(scheduler,'repo',side_effect=OSError):
            with self.assertRaises(OSError):
                scheduler.dispatch(queue,row,'triple')
        self.assertEqual(row['status'],'dispatching')
        self.assertEqual(queue.save.call_count,1)
        source = dict(actor={'login':'github-actions[bot]'}, head_branch='triple', head_repository={'full_name': scheduler.REPOSITORY})
        with patch.object(scheduler,'repo',return_value=dict(workflow_runs=[
                dict(source, display_title='Linux XAO-12345',id=7,html_url='a'),
                dict(source, display_title='Linux XAO-1234',id=8,html_url='b')])):
            self.assertTrue(scheduler.reconcile(row,'triple'))
            self.assertEqual(row['run_id'],8)

    def test_foreign_or_failed_source_run_is_rejected(self):
        context=dict(id=10,default_branch='triple')
        source=dict(id=5,repository=dict(id=10),head_repository=dict(id=10),head_branch='triple',
                    path='.github/workflows/build.yml',event='workflow_dispatch',conclusion='success')
        with patch.object(scheduler,'repo',return_value=source):
            self.assertEqual(scheduler.verified_run(5,context,['build.yml']),source)
            source['head_repository']={'id':11}
            with self.assertRaises(ValueError):
                scheduler.verified_run(5,context,['build.yml'])
