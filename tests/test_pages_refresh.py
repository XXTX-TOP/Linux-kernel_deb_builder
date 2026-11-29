import runpy
import unittest
from datetime import datetime, timezone
from pathlib import Path

covers = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/xao/pages-refresh.py'))['covers']


class PublishedSnapshot(unittest.TestCase):
    def test_only_published_matching_inputs_cover_an_older_trigger(self):
        now = datetime(2026, 11, 29, 9, tzinfo=timezone.utc)
        row = dict(repository='owner/repo', commit='a'*40, collection_started_at='2026-11-29T08:00:00Z')
        self.assertTrue(covers(row, 'owner/repo', 'a'*40, '2026-11-29T07:00:00Z', now))
        for change in (dict(commit='b'*40), dict(repository='foreign/repo'),
                       dict(collection_started_at='2026-11-29T06:00:00Z'),
                       dict(collection_started_at='2026-11-29T11:00:00Z'), dict(collection_started_at='invalid')):
            self.assertFalse(covers(dict(row, **change), 'owner/repo', 'a'*40, '2026-11-29T07:00:00Z', now))
