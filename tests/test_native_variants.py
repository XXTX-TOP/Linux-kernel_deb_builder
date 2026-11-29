from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
resolve = runpy.run_path(str(ROOT / 'scripts/native-variant.py'))['resolve']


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
