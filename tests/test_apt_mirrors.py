import runpy
import unittest
from pathlib import Path

listing = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/apt_mirrors.py'))['mirror_list']


class SnapshotMirrors(unittest.TestCase):
    def test_only_current_snapshot_supplies_metadata(self):
        old = dict(tag='kernel-v7.3.6-r1',signature_verified=True)
        new = dict(old,tag='kernel-v7.3.6-r2',latest=True)
        lines = listing('example/repo',[old,new,dict(old,tag='../outside')]).splitlines()
        self.assertEqual(len(lines),2)
        self.assertTrue(lines[0].endswith('r2/\tpriority:1'))
        self.assertTrue(lines[1].endswith('r1/\tpriority:2 type:deb'))
        with self.assertRaises(ValueError):
            listing('example/repo',[old,dict(new,signature_verified=False)])
