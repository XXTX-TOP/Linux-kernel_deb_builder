import importlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'scripts/xao'), *sys.path]):
    scheduler = importlib.import_module('schedule')


class SchedulerTests(unittest.TestCase):
    def test_stable_queue_pins_the_version_and_skips_a_delivered_pair(self):
        with patch.object(scheduler, 'upstream', return_value='7.3.6'):
            with patch.object(scheduler.subprocess, 'check_output', return_value='{"include":[]}'):
                self.assertIsNone(scheduler.task('kernel-upstream-updated', {}, {}))
            with patch.object(scheduler.subprocess, 'check_output', return_value='{"include":[{"arch":"arm64"}]}'):
                _, inputs, priority, slots, version = scheduler.task('kernel-upstream-updated', {}, {})
        self.assertEqual((inputs['version'], priority, slots, version), ('7.3.6', 1, 4, '7.3.6'))
        self.assertTrue(inputs['publish'])

    def test_reservations_do_not_count_a_running_scheduled_job_twice(self):
        listing = dict(total_count=1, workflow_runs=[dict(id=2)])
        jobs = dict(total_count=2, jobs=[dict(status='in_progress'),dict(status='in_progress')])
        with patch.object(scheduler, 'repo', side_effect=[listing, jobs]):
            free = scheduler.capacity([dict(run_id=2, slots=3), dict(slots=1)])
        self.assertEqual(free, 10)

    def test_retention_is_independent_of_unrelated_new_compilers(self):
        paths = scheduler.recipe_paths('actions-inventory.yml')
        self.assertIn('scripts/xao/retention.py', paths)
        self.assertNotIn('toolchains', paths)
        for config in ('config', 'config-x/arm64/desktop.config'):
            self.assertIn(config, scheduler.recipe_paths('build.yml'))
        release_paths = scheduler.recipe_paths('build.yml')
        for path in ('scripts/lab/guest-init.sh', 'scripts/lab/stage-benchmarks.sh', 'scripts/lab/kunit-report.py'):
            self.assertIn(path, release_paths)
        self.assertNotIn('scripts/lab/installed-media.sh', release_paths)
        self.assertIn('openwrt', scheduler.recipe_paths('immortalwrt.yml'))

    def test_stable_retry_is_bounded_by_branch_head_and_preserves_the_original(self):
        rows = {'first': dict(key='first', status='completed', run_commit='a'*40)}
        self.assertEqual(scheduler.stable_request_key(rows, 'first', 'a'*40), 'first')
        retry = scheduler.stable_request_key(rows, 'first', 'b'*40)
        self.assertNotEqual(retry, 'first')
        rows[retry] = dict(key=retry, base_key='first', status='dispatching', requested_commit='b'*40)
        self.assertEqual(scheduler.stable_request_key(rows, 'first', 'c'*40), retry)
        rows[retry]['status'] = 'completed'
        self.assertEqual(scheduler.stable_request_key(rows, 'first', 'b'*40), retry)

    def test_kernel_publication_binds_the_download_tag_to_the_run_and_commit(self):
        source = dict(id=8, head_sha='a'*40, run_number=12)
        payload = dict(run_id=8, tag='kernel-v7.3.6-r12')
        with patch.object(scheduler, 'verified_run', return_value=source), patch.object(scheduler, 'published', side_effect=lambda t:t):
            with patch.object(scheduler, 'repo', return_value={'sha':'a'*40}):
                self.assertEqual(scheduler.task('kernel-build-completed', payload, {})[1]['source_ref'], payload['tag'])
                with self.assertRaises(ValueError):
                    scheduler.task('kernel-build-completed', dict(payload, tag='kernel-v7.3.6-r13'), {})
            with patch.object(scheduler, 'repo', return_value={'sha':'b'*40}), self.assertRaises(ValueError):
                scheduler.task('kernel-build-completed', payload, {})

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


class ActionsMetrics(unittest.TestCase):
    def test_first_job_wait_and_runner_time_exclude_skipped_and_partial_jobs(self):
        p=Path(__file__).resolve().parents[1]/'scripts/xao'
        with patch.object(sys,'path',[str(p),*sys.path]):
            import runpy
            stats=runpy.run_path(str(p/'analytics.py'))['metrics']
        run=dict(path='.github/workflows/build.yml',status='completed',conclusion='success',run_attempt=1,
                 created_at='2026-01-01T00:00:00Z')
        job=dict(runner_id=5,started_at='2026-01-01T00:00:10Z',completed_at='2026-01-01T00:00:25Z',
                 status='completed',conclusion='success')
        r=stats([dict(run,jobs=[job,dict(job,conclusion='skipped'),dict(job,runner_id=None)])])
        self.assertEqual((r['average_first_runner_wait_seconds'],r['runner_seconds'],r['average_execution_seconds']),(10,15,15))
        self.assertIsNone(stats([])['average_first_runner_wait_seconds'])


class ArtifactIdentity(unittest.TestCase):
    def test_digest_refers_to_exact_run_and_repository(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'scripts/xao'), *sys.path]):
            from provenance import asset
        row = dict(id=2, name='raw', size_in_bytes=15, expired=False, digest='sha256:'+'a'*64,
                   workflow_run=dict(id=3,head_sha='a'*40,repository_id=1,head_repository_id=1))
        self.assertEqual(asset(row,3,'a'*40,'a'*64,2,1)['id'],2)
        for change in [dict(expired=True),dict(digest='sha256:'+'b'*64),dict(id=18)]:
            with self.assertRaises(ValueError):
                asset(dict(row,**change),3,'a'*40,'a'*64,2,1)


class PerformanceBracket(unittest.TestCase):
    def test_narrows_only_between_verified_release_revisions(self):
        import runpy
        module=runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/xao/regression.py'))
        tags=['kernel-v7.3.6-r'+str(i) for i in (2,3,12,80)]
        rows=[dict(tag_name=t,draft=False,prerelease=False) for t in reversed(tags)]
        self.assertEqual(module['lineage'](rows,tags[0],tags[-1]),tags)
        result=module['bracket'](tags,lambda tag: tag in tags[2:])
        self.assertEqual((result['last_below'],result['first_above']),tuple(tags[1:3]))
        self.assertEqual(module['bracket'](tags,lambda _:False)['outcome'],'no-threshold-crossing')


class PatchInputs(unittest.TestCase):
    def test_traversal_and_duplicate_names_rejected(self):
        import runpy
        import tempfile
        write=runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/xao/patch-inputs.py'))['write']
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            write(root,'patch.d/demo.patch',b'diff')
            with self.assertRaises(ValueError):
                write(root,'patch.d/demo.patch',b'more')
            with self.assertRaises(ValueError):
                write(root,'patch.d/../other.patch',b'diff')


class EvidenceRetention(unittest.TestCase):
    def test_only_original_successful_default_branch_evidence_is_eligible(self):
        folder = Path(__file__).resolve().parents[1] / 'scripts/xao'
        with patch.object(sys, 'path', [str(folder), *sys.path]):
            from retention import origin
        project = dict(id=1, default_branch='triple')
        source = dict(id=5, head_branch='triple', head_sha='a'*40, repository_id=1, head_repository_id=1)
        row = dict(id=9, name='sysupgrade-test', size_in_bytes=42, expired=False, digest='sha256:'+'a'*64,
                   workflow_run=source, expires_at='2026-12-01T00:00:00Z')
        run = dict(id=5, repository=project, head_repository=project, head_branch='triple', head_sha='a'*40,
                   event='workflow_dispatch', conclusion='success', path='.github/workflows/openwrt-release.yml')
        self.assertEqual(origin(row, run, project)['run_id'], 5)
        for changed in [dict(event='pull_request'), dict(path='.github/workflows/build.yml'),
                        dict(head_repository={'id':2}), dict(head_branch='other'), dict(conclusion='failure')]:
            with self.assertRaises(ValueError):
                origin(row, dict(run, **changed), project)


class AutomaticRecoveryMetrics(unittest.TestCase):
    def test_manually_restarted_or_incomplete_attempt_does_not_count_as_automatic_success(self):
        folder = Path(__file__).resolve().parents[1]/'scripts/xao'
        with patch.object(sys, 'path', [str(folder), *sys.path]):
            from recovery_metrics import outcome
        report = dict(source_run_id=42, commit='a'*40, workflow='.github/workflows/ci.yml', failed_attempt=1)
        source = dict(id=42, head_sha=report['commit'], path=report['workflow'])
        attempt = dict(source, status='completed', conclusion='success', run_attempt=2,
                       triggering_actor=dict(login='github-actions[bot]'))
        self.assertEqual(outcome(report,source,attempt),'recovered')
        self.assertEqual(outcome(report,source,dict(attempt,conclusion='failure')),'failed')
        self.assertEqual(outcome(report,source,dict(attempt,triggering_actor={'login':'maintainer'})),'unresolved')
        self.assertEqual(outcome(report,source,None),'unresolved')


class GitHubReadBackoff(unittest.TestCase):
    def test_zip_retry_replaces_the_partial_file_and_preserves_permission_failures(self):
        import subprocess
        import tempfile
        folder = Path(__file__).resolve().parents[1]/'scripts/xao'
        with patch.object(sys, 'path', [str(folder), *sys.path]):
            import github_api
        def transfer(*args, stdout, **kwargs):
            stdout.write(b'bad partial' if not calls else b'ZIP')
            calls.append(1)
            return subprocess.CompletedProcess([], 1 if len(calls)==1 else 0, stderr=b'gh: HTTP 503')
        calls = []
        with tempfile.TemporaryFile() as out, patch.object(github_api.subprocess, 'run', side_effect=transfer), patch.object(github_api.time, 'sleep'):
            github_api.download_artifact('repos/a/b/actions/artifacts/1/zip', out)
            out.seek(0)
            self.assertEqual(out.read(), b'ZIP')
        with tempfile.TemporaryFile() as out, patch.object(github_api.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, stderr=b'HTTP 403')), patch.object(github_api, 'api', return_value={'resources':{'core':{'remaining':3,'reset':1000}}}), self.assertRaises(RuntimeError):
            github_api.download_artifact('repos/a/b/actions/artifacts/1/zip', out)

    def test_rate_limits_honor_server_reset_and_permission_errors_remain_terminal(self):
        folder = Path(__file__).resolve().parents[1]/'scripts/xao'
        with patch.object(sys, 'path', [str(folder), *sys.path]):
            from github_api import backoff
        self.assertEqual(backoff({'x-ratelimit-remaining':'0','x-ratelimit-reset':'1120'},403,'',1000,0),122)
        self.assertEqual(backoff({'retry-after':'93'},429,'',1000,0),93)
        self.assertEqual(backoff({},503,'',1000,0),5)
        self.assertIsNone(backoff({},403,'insufficient permission',1000,0))
