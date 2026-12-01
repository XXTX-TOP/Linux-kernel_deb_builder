from pathlib import Path
import os
import subprocess
import tempfile
import unittest


WRAPPER = Path(__file__).resolve().parents[1] / "scripts/xao/export-pages.sh"


class PagesExportRetry(unittest.TestCase):
    def test_service_error_retries_but_integrity_error_fails_immediately(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            pause = directory / "sleep"
            pause.write_text("#!/bin/sh\nexit 0\n")
            pause.chmod(0o755)
            for error, expected in (("gh: HTTP 503", 0), ("Receipt digest mismatch", 7)):
                with self.subTest(error=error):
                    marker = directory / "attempt"
                    marker.unlink(missing_ok=True)
                    command = 'test -f "$1" && exit 0; touch "$1"; echo "$2" >&2; exit 7'
                    result = subprocess.run(["bash", WRAPPER, "sh", "-c", command, "sh", marker, error],
                                            env={**os.environ, "PATH": tmp + os.pathsep + os.environ["PATH"]},
                                            capture_output=True)
                    self.assertEqual(result.returncode, expected)
