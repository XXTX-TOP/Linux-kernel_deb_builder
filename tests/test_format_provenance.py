import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'scripts/formats/validate.py'
spec = importlib.util.spec_from_file_location('format_inputs', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FormatInputTests(unittest.TestCase):
    def test_rejects_escape_and_unlisted_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for line, complaint in (('0'*64+'  ./rpm/../outside.rpm\n', 'Invalid format checksum'),
                                     ('', 'Unlisted')):
                (root/'SHA256SUMS').write_text(line)
                (root/'extra.rpm').write_bytes(b'')
                with self.assertRaisesRegex(ValueError, complaint):
                    module.validate(root, 'amd64')


    def test_signing_requires_completed_install_and_removal_for_the_expected_kernel(self):
        info = dict(arch="arm64", version="7.3.7", kernelrelease="7.3.7-arm64-xxtxtop")
        record = dict(schema_version=1, arch="arm64", version="7.3.7", environment="pinned-image",
                      suite="RPM installation", tests=[dict(name="openEuler", status="PASS", seconds=61)])
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp)
            (report / "report.json").write_text(json.dumps(record))
            for truncated in ("", "Complete!\n", "XXTX_RPM_VERIFIED 7.3.6-arm64-xxtxtop\n"):
                (report / "install.log").write_text(truncated)
                with self.assertRaisesRegex(ValueError, "Missing completed"):
                    module.validate_install(report, "arm64", "openEuler", "pinned-image", info)
            (report / "install.log").write_text("XXTX_RPM_VERIFIED " + info["kernelrelease"] + "\n")
            module.validate_install(report, "arm64", "openEuler", "pinned-image", info)
            for wrong in (("amd64", "openEuler", "pinned-image"), ("arm64", "Anolis", "pinned-image"),
                          ("arm64", "openEuler", "different-image")):
                with self.assertRaisesRegex(ValueError, "Unexpected installation"):
                    module.validate_install(report, *wrong, info)

    def test_complete_native_set_and_independent_artifact_digests(self):
        import hashlib
        import runpy
        import sys
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = dict(arch="arm64", version="7.3.7", tested_commit="a" * 40,
                        qemu_boot_passed=True, compatibility_passed=True)
            (root / "input.json").write_text(json.dumps(info))
            (root / "rpm").mkdir()
            for name in ("rpm/image.rpm", "rpm/image-devel.rpm", "kernel.tar.zst"):
                (root / name).write_text(name)

            def checksums():
                rows = []
                for file in sorted(root.rglob("*")):
                    if file.is_file() and file.name != "SHA256SUMS":
                        rows.append(hashlib.sha256(file.read_bytes()).hexdigest() + "  ./" + str(file.relative_to(root)))
                (root / "SHA256SUMS").write_text("\n".join(rows) + "\n")

            checksums()
            with patch.object(sys, "argv", [str(path), str(root), "arm64"]):
                runpy.run_path(str(path), run_name="__main__")
            (root / "rpm/image.rpm").write_text("changed")
            with self.assertRaisesRegex(ValueError, "digest"):
                module.validate(root, "arm64")
            checksums()
            with self.assertRaisesRegex(ValueError, "build identity"):
                module.validate(root, "amd64")
            (root / "input.json").write_text(json.dumps(dict(info, arch="amd64")))
            checksums()
            with self.assertRaisesRegex(ValueError, "Pacman"):
                module.validate(root, "amd64")
            (root / "pacman").mkdir()
            for name in ("image", "headers"):
                (root / "pacman" / (name + ".pkg.tar.zst")).write_text(name)
            checksums()
            module.validate(root, "amd64")
            (root / "rpm/image-devel.rpm").unlink()
            checksums()
            with self.assertRaisesRegex(ValueError, "Expected RPM"):
                module.validate(root, "amd64")
