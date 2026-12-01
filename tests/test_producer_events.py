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
                assets=[dict(name=f'linux-{kind}-example_{arch}.deb',state='uploaded',digest='sha256:'+digest*64)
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

    def test_route_changed_arm64_pair_keeps_the_reused_amd64_revision_and_checks_publish_job(self):
        manifest=(folder.parents[1]/'tests/fixtures/kernel-v7.3.7-r1138/SHA256SUMS').read_text().splitlines()
        native=[]
        for line in manifest:
            digest,name=line.split('  ',1)
            if name.startswith(('linux-image-','linux-headers-')):
                native.append(dict(name=name,digest='sha256:'+digest,state='uploaded'))
        first=dict(release(1138,version='7.3.7'),assets=native)
        mixed=[dict(a,name=a['name'].replace('1138_arm64','1139_arm64')) for a in native]
        newer=dict(first,tag_name='kernel-v7.3.7-r1139',assets=mixed)
        context=dict(id=1,default_branch='triple')
        run=dict(id=9,run_number=1139,run_attempt=2,path='.github/workflows/build.yml',head_branch='triple',head_sha='a'*40,
                 head_repository=context,repository=context,event='workflow_dispatch',status='completed',conclusion='success')
        routes={'':context,'/actions/runs/9':run,'/actions/runs/9/attempts/2/jobs?per_page=100&page=1':{
                    'jobs':[dict(name='publish',conclusion='success')]},'/releases?per_page=100&page=1':[newer,first],
                '/commits/'+newer['tag_name']:{'sha':run['head_sha']}}
        producer=MODULE['producer']
        with patch.dict(producer.__globals__,repo=routes.__getitem__):
            expected=dict(event='kernel-build-completed',payload=dict(run_id=9,tag=newer['tag_name']))
            self.assertEqual(producer(9,'route'),expected)
            self.assertEqual(producer(9,'kernel-tag'), {'tag':newer['tag_name']})
            missing_arm = [dict(a) for a in mixed]
            for item in missing_arm:
                if item['name'].endswith('_arm64.deb'):
                    item['name']=item['name'].replace('_arm64.deb','_amd64.deb')
            newer['assets']=missing_arm
            with self.assertRaisesRegex(ValueError,'Duplicated'):
                producer(9,'route')
            one_header=[dict(a) for a in mixed]
            for item in one_header:
                if item['name'].startswith('linux-headers-') and item['name'].endswith('_arm64.deb'):
                    item['name']=item['name'].replace('1139_arm64','1138_arm64')
            newer['assets']=one_header
            with self.assertRaisesRegex(ValueError,'matching public image'):
                producer(9,'route')
