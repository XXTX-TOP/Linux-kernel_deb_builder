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

    def test_public_evidence_lookup_applies_collection_and_architecture_filters(self):
        import io
        import json
        from unittest.mock import Mock
        def response(collection, record, redirected=False):
            blob = io.BytesIO(json.dumps(record).encode())
            blob.geturl = lambda: E["CENTER"] + ("other" if redirected else collection) + ".json"
            return blob
        source = "project/actions"
        meta = dict(generated_at="snapshot time", source=source)
        release = dict(tag="kernel-v7.3.7-r1", assets=[dict(name=a, arch=a) for a in ("arm64", "amd64", "all")])
        lab = [dict(version="7.3.7", arch=arch, name=n) for arch, n in
               (("arm64", "Compile"), ("amd64", "Compile"), ("arm64", "Boot"), ("arm64", "compile again"))]
        lookup = E["lookup"]
        with patch.dict(lookup.__globals__, urlopen=lambda *a, **kw: response("lab", dict(meta, items=lab))):
            result = lookup("lab", version="7.3.7", architecture="arm64", query="compile", limit=1)
            self.assertEqual((source, [lab[0]]), (result["source"], result["items"]))
            self.assertEqual([], lookup("lab", version="7.3.6")["items"])
        with patch.dict(lookup.__globals__, urlopen=lambda *a, **kw: response("releases", dict(meta, items=[release]))):
            row, = lookup("releases", architecture="amd64")["items"]
            self.assertEqual(["amd64", "all"], [r["arch"] for r in row["assets"]])
        for fn, message in (
            (lambda: response("lab", {}, True), "redirected"),
            (lambda: response("lab", dict(items={})), "Invalid"),
        ):
            with patch.dict(lookup.__globals__, urlopen=lambda *a, **kw: fn()), self.assertRaisesRegex(ValueError, message):
                lookup("lab")
        opener = Mock()
        with patch.dict(lookup.__globals__, urlopen=opener):
            for collection, limit in (("external", 2), ("lab", 100)):
                with self.assertRaises(ValueError):
                    lookup(collection, limit=limit)
        opener.assert_not_called()

    def test_patch_scope_parses_git_patch_without_applying_it_or_guessing_compile_results(self):
        root = Path(__file__).resolve().parents[1]
        sample = (root / "tests/fixtures/kernel-doc-example.patch").read_text()
        row = E["patch_scope"](sample)
        self.assertFalse(row["applied"])
        self.assertFalse(row["compiled"])
        self.assertTrue(row["files"])
        for prefix, expected in (("include/uapi/linux", "userspace ABI"), ("drivers/pci", "configuration")):
            target = f"{prefix}/Kconfig"
            diff = f"--- a/{target}\n+++ b/{target}\n@@ -1 +1 @@\n-old\n+new\n"
            self.assertEqual(expected, E["patch_scope"](diff)["files"][0]["area"])
        for text in ("", "x"*262145):
            with self.assertRaisesRegex(ValueError, "256 KiB"):
                E["patch_scope"](text)
        with self.assertRaises(subprocess.CalledProcessError):
            E["patch_scope"]("broken diff")
        with self.assertRaisesRegex(ValueError, "path"):
            E["patch_scope"]("--- a/../outside\n+++ b/../outside\n@@ -1 +1 @@\n-a\n+b\n")

    def test_diagnostics_and_build_form_respect_input_bounds(self):
        with self.assertRaisesRegex(ValueError, "100,000"):
            E["build_diagnosis"]("x"*100001, "compile")
        report = E["build_diagnosis"]("error: No space left on device", "Compile kernel")
        self.assertEqual({"category", "advice", "diagnostics"}, set(report))
        with self.assertRaisesRegex(ValueError, "input bounds"):
            E["config_review"]("CONFIG_ARM64=y", "arm64", "generic", ["invalid/driver"])
        with self.assertRaisesRegex(ValueError, "resolved"):
            E["config_review"]("# comments", "amd64", "generic", [])
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "https://example.org/issues/1")):
            with self.assertRaisesRegex(ValueError, "issue tracker"):
                E["submit"]({"title": "test", "body": "test"})
