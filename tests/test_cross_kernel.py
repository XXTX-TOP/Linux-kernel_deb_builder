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

    def test_cross_report_only_passes_completed_phases_in_producer_order(self):
        import json
        import os
        from unittest.mock import patch
        env = dict(GITHUB_RUN_ID="42", GITHUB_SHA="a"*40, TARGET_ARCH="riscv64", HARDWARE="generic", VERSION="7.3.7")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env):
            out = Path(tmp)
            phases = [f"{phase}\tPASS\t2" for phase in LIB["PHASES"]]
            for rows in ([], phases[:-1], list(reversed(phases)), [phases[0]] + phases):
                (out / "steps.tsv").write_text("\n".join(rows))
                with self.assertRaises(ValueError):
                    LIB["report"](out, 0)
            (out / "steps.tsv").write_text("\n".join(phases))
            LIB["report"](out, 0)
            report = json.loads((out / "report.json").read_text())
            self.assertEqual([row["status"] for row in report["tests"]], ["PASS"]*5 + ["SKIP"])
            (out / "steps.tsv").write_text(phases[0].replace("PASS", "FAIL"))
            LIB["report"](out, 1)
            self.assertEqual(json.loads((out / "report.json").read_text())["status"], "FAIL")

    def test_reads_target_elf_bytes_from_real_debian_packages(self):
        import shutil
        import subprocess
        if not shutil.which("dpkg-deb") or not shutil.which("clang"):
            self.skipTest("Requires dpkg-deb and a cross-capable Clang")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / "input"; control = package / "DEBIAN"
            control.mkdir(parents=True)
            (control / "control").write_text("Package: cross-test\nVersion: 1\nArchitecture: riscv64\n"
                                             "Maintainer: Test <test@example.invalid>\nDescription: Test fixture\n")
            source = root / "fixture.c"; source.write_text("int xxtx_test(void) { return 0; }\n")
            obj = package / "dummy.ko"
            subprocess.run(["clang", "--target=riscv64-linux-gnu", "-c", source, "-o", obj], check=True)
            deb = root / "cross.deb"
            subprocess.run(["dpkg-deb", "--build", package, deb], check=True)
            LIB["check_package"](deb, "riscv64", "image")
            with self.assertRaisesRegex(ValueError, "wrong ELF architecture"):
                LIB["check_package"](deb, "loong64", "image")
            with self.assertRaisesRegex(ValueError, "missing target ELF"):
                LIB["check_package"](deb, "riscv64", "headers")
