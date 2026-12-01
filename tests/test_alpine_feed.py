import gzip
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest


path = Path(__file__).resolve().parents[1] / "scripts/alpine/split-control.py"
spec = importlib.util.spec_from_file_location("alpine_control", path)
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


def header(name):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        archive.addfile(tarfile.TarInfo(name))
    return gzip.compress(stream.getvalue())


class AlpineFeedTests(unittest.TestCase):
    def test_resigning_preserves_compressed_control_and_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            metadata, payload = header(".PKGINFO"), header("boot/vmlinuz")
            package = root / "kernel.apk"
            package.write_bytes(header(".SIGN.RSA.original-key") + metadata + payload)
            control.split(package, root)
            self.assertEqual(metadata, (root / "control.gz").read_bytes())
            self.assertEqual(payload, (root / "payload.gz").read_bytes())

    def test_refuses_missing_signature_or_package_control(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for first, second in (("unexpected", ".PKGINFO"), (".SIGN.RSA.key", "unexpected")):
                package = root / "kernel.apk"
                package.write_bytes(header(first) + header(second) + header("boot/vmlinuz"))
                with self.assertRaises(ValueError):
                    control.split(package, root)
