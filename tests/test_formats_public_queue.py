import io
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/formats/queue-public-check.py'))
QUEUE = MODULE['queue']
TAG = 'formats-v7.3.7-r42'
RECEIPT = {'name': 'public-clients-for-' + TAG, 'expired': False}


class PublishedFormatsQueue(unittest.TestCase):
    def test_only_new_and_unambiguous_publications_can_request_checks(self):
        select = MODULE['receipt_tag']
        self.assertIsNone(select([dict(RECEIPT, expired=True), {'name': 'signed-formats', 'expired': False}]))
        self.assertEqual(select([RECEIPT]), TAG)
        for art in [[RECEIPT, RECEIPT], [dict(RECEIPT, name='public-clients-for-other')]]:
            with self.assertRaises(ValueError):
                select(art)
        with self.assertRaises(ValueError):
            QUEUE('../repo', 'triple', '1')

    def test_publication_dispatch_then_repeated_deployments(self):
        runs = []
        dispatched = []
        def api(path, *args):
            if '/artifacts' in path:
                return [{'artifacts': [RECEIPT]}]
            if '/runs?' in path:
                return [{'workflow_runs': runs}]
            self.assertIn('inputs[tag]=' + TAG, args)
            self.assertIn('ref=triple', args)
            dispatched.append(path)
            runs.append({'display_title': 'Verify public clients · ' + TAG, 'html_url': 'test'})
            return {'workflow_run_id': 13, 'html_url': 'test'}

        with patch.dict(QUEUE.__globals__, api=api), patch.dict(QUEUE.__globals__, verify_feed=lambda repo, tag: None):
            QUEUE('sample/repo', 'triple', '9')
            QUEUE('sample/repo', 'triple', '9')
        self.assertEqual(dispatched, ['repos/sample/repo/actions/workflows/formats-public.yml/dispatches'])

    def test_public_feed_must_point_to_the_same_release_and_require_signatures(self):
        fn = MODULE['verify_feed']
        url = f'https://sample.github.io/repo/repos/{TAG}/rpm/amd64/'
        body = f'baseurl={url}\nrepo_gpgcheck=1\ngpgcheck=1\n'.encode()
        with patch.dict(fn.__globals__, urlopen=lambda *_args, **_kw: io.BytesIO(body)):
            fn('sample/repo', TAG)
        with patch.dict(fn.__globals__, urlopen=lambda *_args, **_kw: io.BytesIO(b'gpgcheck=0')), patch('time.sleep'):
            with self.assertRaises(RuntimeError):
                fn('sample/repo', TAG)

    def test_existing_release_without_a_new_receipt_never_dispatches(self):
        from unittest.mock import Mock
        api = Mock(return_value=[{'artifacts': []}])
        with patch.dict(QUEUE.__globals__, api=api):
            QUEUE('sample/repo', 'triple', '9')
        self.assertEqual(api.call_count, 1)
