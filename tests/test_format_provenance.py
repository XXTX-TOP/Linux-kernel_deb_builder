import importlib.util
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
