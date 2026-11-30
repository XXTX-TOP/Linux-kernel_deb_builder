import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("header_abi", ROOT / "scripts/check-header-abi.py")
assert spec and spec.loader
abi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)


class HeaderCompatibilityTests(unittest.TestCase):
    def test_imported_libc_only(self):
        sample = """Version definition section '.gnu.version_d' contains 1 entry:
  0004: Rev: 1 Flags: none Index: 2 Cnt: 1 Name: GLIBC_2.39
Version needs section '.gnu.version_r' contains 2 entries:
  0x0010: Name: GLIBC_2.35 Flags: none Version: 3
  0x0020: Name: GLIBC_2.38 Flags: none Version: 5
  0x0030: Name: GLIBC_ABI_DT_RELR Flags: none Version: 6
"""
        self.assertEqual(abi.incompatible_versions(sample), ["GLIBC_2.38", "GLIBC_ABI_DT_RELR"])
        self.assertEqual(abi.incompatible_versions("No version information found in this file."), [])

    def test_recursive_make_scopes_static_linkage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tool = root / "tools" / "objtool"
            tool.mkdir(parents=True)
            (root / "Makefile").write_text("all:\n\t@echo root=$(HOSTLDFLAGS) legacy=$(KBUILD_HOSTLDFLAGS) modpost=$(HOSTLDLIBS_modpost) stage=$(HOSTLDLIBS_mod/modpost) cpio=$(HOSTLDLIBS_gen_init_cpio)\n\t@$(MAKE) -s -C tools/objtool\n")
            (tool / "Makefile").write_text("all:\n\t@echo objtool=$(HOSTLDFLAGS) legacy=$(KBUILD_HOSTLDFLAGS) probe=$(HOSTCFLAGS) pkg=$(HOSTPKG_CONFIG)\n")
            result = subprocess.check_output([
                "make", "-s", "-C", str(root), f"MAKEFILES={ROOT / 'packaging/portable-host-tools.mk'}",
            ], text=True)
            self.assertIn("root= legacy= modpost=-static stage=-static cpio=-static", result)
            self.assertIn("objtool=-static legacy=-static probe=-static pkg=pkg-config --static", result)
