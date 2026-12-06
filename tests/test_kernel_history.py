import hashlib
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'scripts/xao'), *sys.path]):
    import archive_source
    import kernel_history as history
    import schedule


def row(binary=True):
    return dict(source=history.ROOT + 'example', source_kind='tarball', dual_arch_candidate=binary)


class KernelHistoryTests(unittest.TestCase):
    def test_upstream_trees_signatures_and_patch_only_versions(self):
        def release(v):
            return [f'linux-{v}.tar.gz', f'linux-{v}.tar.xz', f'linux-{v}.tar.sign']
        folders = {'': ['v7.x/', 'v3.x/', 'v1.0/', 'v1.1/', 'Historic/', 'v2.6/', 'tools/'],
                   'Historic/': ['linux-0.01.tar.gz', 'old-versions/'], 'Historic/old-versions/': ['old/', 'tytso/'],
                   'Historic/old-versions/tytso/': ['linux-0.10.tar.gz'], 'v1.1/': ['v1.1.0.tar.xz', 'patch2.gz'],
                   'Historic/old-versions/old/': ['linux-0.95c%2B.tar.gz'],
                   'v7.x/': release('7.3.7') + ['linux-7.3.6.tar.xz', 'linux-7.4-rc1.tar.xz'],
                   'v3.x/': release('3.6') + release('3.7'), 'v1.0/': ['patch1.gz', 'patch1.xz'],
                   'v2.6/': ['longterm/'], 'v2.6/longterm/': ['v2.6.32/'],
                   'v2.6/longterm/v2.6.32/': release('2.6.32.71')}
        rows = history.inventory(folders.__getitem__)
        self.assertEqual({v for v, r in rows.items() if r['dual_arch_candidate']}, {'7.3.7', '3.7'})
        self.assertIn('2.6.32.71', rows)
        self.assertEqual(rows['1.0.1']['source_kind'], 'patch')
        self.assertTrue(rows['1.0.1']['source'].endswith('patch1.xz'))
        self.assertIn('0.95c+', rows)
        self.assertIn('0.10', rows)
        self.assertIn('1.1.0', rows)
        self.assertEqual(rows['1.1.2']['source_kind'], 'patch')
        self.assertFalse(rows['7.4-rc1']['dual_arch_candidate'])

    def test_backfill_order_and_publication_evidence(self):
        rows = {v:row() for v in ['7.3.10', '7.3.9', '7.3.8', '7.3.7', '7.3.6']}
        releases = {'7.3.9': ['kernel-v7.3.9-r2'], '6.1': ['kernel-v6.1-r3']}
        req = dict(event='historical-kernel', identity='7.3.8', inputs={'publish':True},
                   status='completed', conclusion='failure', url='run', created_at='2026-12-06')
        records, selected = history.make_catalog(rows, '7.3.10', releases, {'a':req})
        self.assertEqual(selected, '7.3.7')
        self.assertEqual(records[-1]['version'], '6.1')
        self.assertEqual(records[2]['result'], 'failure')
        self.assertEqual(history.make_catalog(rows, '7.3.10', releases, {'a':dict(req, status='submitted')})[1], '')
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            history.write_catalog(folder, records)
            self.assertIn('kernel-v7.3.9-r2', (folder / '7.3.md').read_text())
            self.assertTrue((folder / 'catalog.json').exists())

    def test_historical_route_and_same_commit_retry(self):
        with patch.object(schedule, 'upstream', return_value='7.3.5'):
            for event, args, publish in [('historical-kernel', {}, True), ('custom-kernel', {}, False),
                                         ('historical-kernel', {'architecture':'arm64'}, False)]:
                self.assertEqual(schedule.exact_kernel(event, dict(version='7.3.5', **args))[1]['publish'], publish)
        rows = {'base':dict(key='base', status='completed', requested_commit='head', conclusion='failure',
                            completed_at='2026-12-01T00:00:00+00:00')}
        now = schedule.datetime.fromisoformat('2026-12-01T06:00:00+00:00')
        self.assertEqual(schedule.stable_request_key(rows, 'base', 'head', now-schedule.timedelta(seconds=1)), 'base')
        for _ in range(2):
            key = schedule.stable_request_key(rows, 'base', 'head', now)
            self.assertNotIn(key, rows)
            rows[key] = dict(rows['base'], base_key='base', key=key, completed_at=now.isoformat())
            now += schedule.timedelta(hours=7)
        self.assertEqual(schedule.stable_request_key(rows, 'base', 'head', now), key)

    def test_backfill_retries_a_missing_release_and_moves_on_after_three_attempts(self):
        now = schedule.datetime.fromisoformat('2026-12-06T12:00:00+00:00')
        request = dict(status='completed', conclusion='failure', recipe='same',
                       completed_at='2026-12-06T06:00:00+00:00')
        self.assertTrue(history.backfill_due([request], 'same', now))
        self.assertFalse(history.backfill_due([request], 'same', now-schedule.timedelta(seconds=1)))
        self.assertFalse(history.backfill_due([request]*3, 'same', now))
        self.assertTrue(history.backfill_due([request]*3, 'changed', now))
        self.assertFalse(history.backfill_due([dict(request, conclusion='success')], 'same', now))
        rows = {v:row() for v in ['7.3.8', '7.3.7', '7.3.6']}
        failed = dict(request, event='historical-kernel', identity='7.3.7', inputs={'publish':True},
                      url='run', created_at=request['completed_at'])
        for count, expected in [(1, '7.3.7'), (3, '7.3.6')]:
            requests = {str(i):failed for i in range(count)}
            self.assertEqual(history.make_catalog(rows, '7.3.8', {}, requests, recipe='same', now=now)[1], expected)

    def test_previous_catalog_retains_missing_sources_without_scheduling_them(self):
        current = {'7.3.7': row()}
        prior = [dict(version='0.11', source=history.ROOT+'Historic/old-versions/linux-0.11.tar.gz', source_kind='tarball'),
                 dict(version='6.9-rc3', source=history.TAG_PAGE+'6.9-rc3', source_kind='git-tag', tag_object='a'*40),
                 dict(version='7.3.7', source='old-url'), dict(version='5.0')]
        history.retain_archives(current, prior)
        self.assertEqual(current['7.3.7'], row())
        self.assertFalse(current['0.11']['dual_arch_candidate'])
        self.assertTrue(current['6.9-rc3']['previously_indexed'])
        catalog, _ = history.make_catalog(current, '7.3.7', {}, {})
        self.assertEqual(history.next_source(catalog, set(), '', ''), {})
        with self.assertRaises(ValueError):
            history.retain_archives({}, [dict(prior[0], source='https://untrusted.invalid/foo')])
        with self.assertRaises(ValueError):
            history.retain_archives({}, [dict(prior[1], tag_object='HEAD')])

    def test_mainline_candidate_tags_are_pinned_and_archive_inputs_are_bound(self):
        oid = '3' * 40
        refs = f'{oid}\trefs/tags/v6.9-rc3\n{oid}\trefs/tags/v2.6.31-rc1\njunk refs/tags/v7.4-rc1'
        with patch.object(history.subprocess, 'check_output', return_value=refs):
            rows = history.mainline_candidates()
        self.assertEqual(set(rows), {'6.9-rc3', '2.6.31-rc1'})
        self.assertEqual(rows['6.9-rc3']['tag_object'], oid)
        self.assertFalse(rows['6.9-rc3']['dual_arch_candidate'])
        with tempfile.TemporaryDirectory() as tmp:
            for version, url, tag in [('6.9', history.TAG_PAGE + '6.9', oid),
                                      ('6.9-rc3', 'https://example.com', oid),
                                      ('6.9-rc3', history.TAG_PAGE + '6.9-rc3', 'HEAD')]:
                with self.assertRaises(ValueError):
                    archive_source.archive_tag(version, url, tag, Path(tmp))

    def test_source_rotation_and_invalid_names(self):
        records = [dict(row(False), version=v) for v in ['0.01', '0.11', '1.0']]
        self.assertEqual(history.next_source(records, {'source-v0.01'}, '', '0.11')['version'], '1.0')
        self.assertEqual(history.next_source(records, set(), '', '1.0')['version'], '0.01')
        self.assertEqual(history.next_source(records, set(), '0.11', '')['version'], '0.11')
        with self.assertRaises(ValueError):
            history.next_source(records, set(), '9.99', '')
        for url in ['https://example.com/linux-0.01.tar.gz', history.ROOT+'../linux-0.01.tar.gz',
                    history.ROOT+'Historic/linux-0.12.tar.gz']:
            with self.assertRaises(ValueError):
                archive_source.archive_name('0.01', url)
        self.assertEqual(archive_source.archive_name('1.0.3', history.ROOT+'v1.0/patch3.xz'), 'patch3.xz')

    def test_source_release_accepts_only_pinned_signer_and_matching_archive_bytes(self):
        name = 'linux-0.01.tar.gz'
        url = history.ROOT + 'Historic/' + name
        digest = hashlib.sha256(b'kernel').hexdigest()
        for fingerprint, body, valid in [(archive_source.AUTOSIGNER, b'kernel', True),
                                         ('0'*40, b'kernel', False), (archive_source.AUTOSIGNER, b'other', False)]:
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp)
                checked = SimpleNamespace(stdout=f'{digest}  {name}\n', stderr=f'[GNUPG:] VALIDSIG {fingerprint} data')
                with patch.object(archive_source, 'download', side_effect=lambda u,p:p.write_bytes(body)), \
                     patch.object(archive_source.subprocess, 'run', return_value=checked):
                    if valid:
                        archive_source.verify('0.01', url, path)
                    else:
                        with self.assertRaises(ValueError):
                            archive_source.verify('0.01', url, path)
