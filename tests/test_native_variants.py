from pathlib import Path
import json
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VARIANT = runpy.run_path(str(ROOT / 'scripts/native-variant.py'))
resolve = VARIANT['resolve']


class NativeVariants(unittest.TestCase):
    def test_standard_packages_keep_their_existing_identity(self):
        self.assertEqual(resolve('all', 'upstream', 'generic'), dict(target='all', suffix='', fragments=[]))

    def test_all_selects_only_architectures_available_for_the_distribution_and_hardware(self):
        self.assertEqual(resolve('all', 'deepin-23', 'generic')['target'], 'amd64')
        self.assertEqual(resolve('all', 'deepin-25', 'phytium')['target'], 'arm64')
        self.assertEqual(resolve('all', 'openkylin-3', 'generic')['target'], 'all')
        with self.assertRaisesRegex(ValueError, 'No native target'):
            resolve('all', 'deepin-23', 'kunpeng')

    def test_variant_suffix_and_exact_fragment_paths(self):
        target = resolve('amd64', 'deepin-25', 'hygon')
        self.assertEqual(target['suffix'], '-deepin-25-hygon')
        self.assertEqual(target['fragments'][0], 'configs/architectures/amd64.config')
        self.assertEqual(target['fragments'][-1], 'configs/hardware/hygon.config')
        self.assertTrue(all((ROOT / f).is_file() for f in target['fragments']))
        for distro, hardware in [('deepin-25', '../hygon'), ('upstream', 'loongson'), ('../openkylin-3', 'generic')]:
            with self.subTest(distro=distro, hardware=hardware), self.assertRaises(ValueError):
                resolve('amd64', distro, hardware)

    def test_packaged_identity_must_match_effective_variant_suffix(self):
        suffix = '-openkylin-3-phytium'
        base = '-arm64-xxtxtop-minimal'
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / 'kernel.config').write_text(f'CONFIG_LOCALVERSION="{base}{suffix}"\n')
            info = root / 'build-info.json'
            info.write_text(json.dumps(dict(kernelrelease=f'7.3.6{base}')))
            with self.assertRaisesRegex(ValueError, 'Packaged kernel release'):
                VARIANT['check_identity'](root, 'arm64', suffix)
            info.write_text(json.dumps(dict(kernelrelease=f'7.3.6{base}{suffix}')))
            VARIANT['check_identity'](root, 'arm64', suffix)
