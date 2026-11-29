import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

folder = Path(__file__).resolve().parents[1]/'scripts/xao'
with patch.object(sys, 'path', [str(folder), *sys.path]):
    MODULE = runpy.run_path(str(folder/'producer-event.py'))


def release(revision, digest='a', version='7.3.6'):
    return dict(draft=False, prerelease=False, published_at='2026-11-29', tag_name=f'kernel-v{version}-r{revision}',
                assets=[dict(name=f'linux-{kind}-example_{arch}.deb',digest='sha256:'+digest*64)
                        for kind in ('image','headers') for arch in ('amd64','arm64')])


class PublicationEvents(unittest.TestCase):
    def test_fixed_release_is_bound_to_producer_even_if_rolling_has_advanced(self):
        old, new = release(9), release(10)
        self.assertEqual(MODULE['find_release'](dict(run_number=9), [new,old]), old)
        with self.assertRaises(ValueError):
            MODULE['find_release'](dict(run_number=11), [new,old])

    def test_unchanged_native_packages_do_not_queue_another_distribution_matrix(self):
        first, next_release, changed = release(9), release(10), release(11,'b')
        self.assertFalse(MODULE['packages_changed'](next_release, [first, next_release, changed]))
        self.assertTrue(MODULE['packages_changed'](changed, [first, next_release, changed]))
        self.assertTrue(MODULE['packages_changed'](release(12,version='7.4'), [first, next_release]))
