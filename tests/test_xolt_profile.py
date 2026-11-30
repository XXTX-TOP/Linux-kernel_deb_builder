import hashlib
import json
import runpy
import tempfile
import unittest
import zipfile
from pathlib import Path


PROFILE = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/xolt/source-profile.py'))


class ProfileEvidence(unittest.TestCase):
    def test_profile_identity_excludes_only_commands_after_train_exits(self):
        script = (Path(__file__).resolve().parents[1] / 'scripts/xolt/source-build.sh').read_bytes()
        training = PROFILE['training_program']
        self.assertNotIn(b'build_targets+=', training(script))
        self.assertIn(b'LLVM_BUILD_INSTRUMENTED=IR', training(script))
        self.assertNotEqual(training(script), training(script.replace(b'build-targets distribution', b'build-targets clang', 1)))
        with self.assertRaises(ValueError):
            training(script.replace(b'    exit 0\n', b'    true\n'))

    def test_measurements_accept_both_historical_and_compact_jq_output(self):
        read_cells = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/xolt/pair-report.py'))['read_cells']
        with tempfile.TemporaryDirectory() as root:
            cells = Path(root) / 'cells.jsonl'
            cells.write_text('{\n  "pair": 1\n}\n{"pair":2}\n')
            self.assertEqual(read_cells(cells), [{"pair": 1}, {"pair": 2}])
            cells.write_text('{"pair":1}\n{"pair":')
            with self.assertRaises(ValueError):
                read_cells(cells)

    def test_exact_training_inputs_before_commands_run(self):
        log = """2026-11-29T14:52:56.000Z ##[group]Run result=$(python3 scripts/xolt/source-plan.py "$COMPONENT" "$ARCH" "$SELECTED")
2026-11-29T14:52:57.001Z env:
2026-11-29T14:52:57.002Z   ARCH: arm64
2026-11-29T14:52:57.003Z   COMPONENT: clang
2026-11-29T14:52:57.004Z   SELECTED: pgo-lto-bolt
2026-11-29T14:52:57.005Z   EXACT: 7.3.6
2026-11-29T14:52:57.006Z ##[endgroup]
2026-11-29T14:52:57.007Z   ARCH: amd64"""
        PROFILE['validate_header'](log, 'arm64', '7.3.6')
        for arch, version in [('arm64', '7.3.7'), ('amd64', '7.3.6')]:
            with self.assertRaises(ValueError):
                PROFILE['validate_header'](log, arch, version)
        with self.assertRaises(ValueError):
            PROFILE['validate_header'](log + log, 'arm64', '7.3.6')

    def test_profile_bytes_digest_and_identity(self):
        expected = dict(arch='arm64', version='7.3.6')
        for case in ['safe', 'legacy', 'foreign', 'bad-checksum', 'extra']:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                output = base / 'profile'
                output.mkdir()
                files = {'kernel.profdata': b'profile', 'profile.txt': b'details'}
                if case != 'legacy':
                    files['training-info.json'] = json.dumps(dict(expected, arch='amd64') if case == 'foreign' else expected).encode()
                sums = ''.join(hashlib.sha256(data).hexdigest() + '  ' + key + '\n' for key, data in files.items())
                files['SHA256SUMS'] = (sums if case != 'bad-checksum' else 'bad').encode()
                if case == 'extra':
                    files['../extra'] = b'X'
                with zipfile.ZipFile(base / 'bundle.zip', 'w') as z:
                    for key, data in files.items():
                        z.writestr(key, data)
                if case in ('safe', 'legacy'):
                    self.assertEqual(PROFILE['unpack'](base / 'bundle.zip', output, expected), case == 'safe')
                else:
                    with self.assertRaises(ValueError):
                        PROFILE['unpack'](base / 'bundle.zip', output, expected)


class MatchedComparison(unittest.TestCase):
    def test_complete_booted_pairs_require_identical_config_and_balanced_order(self):
        make_report = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/xolt/pair-report.py'))["report"]
        def row(run, pair, pos, secs):
            return dict(name=f"compiler-{run}", status="PASS", seconds=secs, detail=dict(source_run=run, pair=pair,
                        position=pos, config_sha256="a" * 64, package_seconds=12, image="pinned", booted=True))
        rows = [row(1, 1, 1, 120), row(2, 1, 2, 100), row(2, 2, 1, 110), row(1, 2, 2, 130)]
        result = make_report(rows, [1, 2])
        self.assertEqual([r['seconds'] for r in result['tests']], [125, 105])
        self.assertEqual(result['median_change_percent'], -16)
        with self.assertRaises(ValueError):
            make_report(rows[:-1], [1, 2])
        with self.assertRaises(ValueError):
            make_report(rows[::-1], [1, 2])
        rows[-1]["detail"]["config_sha256"] = "b" * 64
        with self.assertRaises(ValueError):
            make_report(rows, [1, 2])
