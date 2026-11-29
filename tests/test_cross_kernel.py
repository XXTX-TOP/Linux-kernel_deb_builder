import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = runpy.run_path(str(ROOT / 'scripts/cross-evidence.py'))


class CrossKernelTests(unittest.TestCase):
    def test_matrix_rejects_incompatible_hardware(self):
        self.assertEqual(set(LIB['plan']('all', 'generic')['arch']), {'riscv64', 'loong64'})
        self.assertEqual(LIB['plan']('riscv64', 'spacemit'), {'arch': ['riscv64']})
        for pair in [('riscv64', 'loongson'), ('all', 'spacemit'), ('loong64', 'unspecified'), ('amd64', 'hygon')]:
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                LIB['plan'](*pair)

    def test_discarded_hardware_symbol_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            effective = Path(temp) / '.config'
            effective.write_text('CONFIG_ARCH_CIX=y\nCONFIG_MAILBOX=y\n')
            with self.assertRaisesRegex(ValueError, 'CONFIG_CIX_MBOX'):
                LIB['check_config'](effective, [ROOT / 'configs/hardware/cix.config'])

    def test_host_program_mislabeled_as_a_cross_header_is_rejected(self):
        ident = b'\x7fELF\x02\x01' + b'\0' * 12
        for arch, machine in [('riscv64', 243), ('loong64', 258)]:
            with self.subTest(arch=arch):
                self.assertTrue(LIB['elf_target'](ident + machine.to_bytes(2, 'little'), arch))
                self.assertFalse(LIB['elf_target'](ident + (62).to_bytes(2, 'little'), arch))
                self.assertFalse(LIB['elf_target'](b'\x7fELF', arch))
