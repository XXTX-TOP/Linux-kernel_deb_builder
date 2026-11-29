"""Verify the Kernel MCP boundary without requiring the optional protocol SDK."""
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import patch

E = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/kernel-mcp/evidence.py'))


class KernelMCPTests(unittest.TestCase):
    def test_build_requests_share_the_issue_parser_and_reject_extra_fields(self):
        request = E['build_request']('exact', 'arm64', 'minimal', 'gcc', '7.3.6', '', True)
        self.assertEqual(request['inputs']['version'], '7.3.6')
        with self.assertRaises(ValueError):
            E['build_request']('stable', 'arm64\n### Compiler', 'minimal', 'gcc', '', '', True)
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, E['GITHUB']+'/issues/123\n')) as run:
            self.assertEqual(E['submit'](request)['status'], 'submitted for maintainer review')
            self.assertEqual(run.call_args.kwargs['input'], request['body'])

    def test_hardware_advice_distinguishes_disabled_modular_and_unknown_drivers(self):
        data = E['config_review']('CONFIG_ARM64=y\nCONFIG_VIRTIO_NET=m\n# CONFIG_IWLWIFI is not set',
                                  'arm64', 'minimal', ['virtio_net','unmapped','iwlwifi'])
        self.assertFalse(data['boot_requirements_passed'])
        self.assertEqual({r['driver']:r['resolved'] for r in data['hardware']},
                         {'virtio_net':'m', 'unmapped':'unknown', 'iwlwifi':'n'})

    def test_release_note_comparison_uses_only_verified_snapshots(self):
        old = dict(tag='old', url='old-url', published_at='2026-01-01', version='7.3',
                   signature_verified=True, assets=[dict(name='image.deb',digest='old')])
        new = dict(old, tag='new', url='new-url', published_at='2026-01-02', assets=[dict(name='image.deb',digest='new')])
        summary = E['release_summary']
        with patch.dict(summary.__globals__, snapshot=lambda name:dict(generated_at='now',items=[old,new,dict(new,tag='unsigned',signature_verified=False)])):
            self.assertEqual(summary('new','old')['added_or_changed'], ['image.deb'])
            with self.assertRaises(ValueError):
                summary('unsigned')
            with self.assertRaises(ValueError):
                summary('old','new')

    def test_cve_lookup_does_not_imply_a_version_match(self):
        with self.assertRaises(ValueError):
            E['lookup']('security', version='7.3.6')
