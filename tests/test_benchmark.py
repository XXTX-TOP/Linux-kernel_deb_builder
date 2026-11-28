import contextlib
import io
import runpy
import unittest
from pathlib import Path

REPORT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/bench-report.py"))


def sample_rows():
    for sample in range(6):
        for variant, scale in (("baseline", 1), ("candidate", 2)):
            duration = ((sample * scale) if sample else 9999) * 1_000_000
            yield dict(sample=sample, variant=variant, boot_ns=duration, getpid_ns=duration, pipe_ns=duration)


class BenchmarkTests(unittest.TestCase):
    def test_summary_excludes_warmups_and_preserves_measurement_range(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            REPORT["summarize"](sample_rows())
        self.assertIn("3.00 [1.00, 5.00] | 6.00 [2.00, 10.00] | +100.00%", output.getvalue())
        self.assertNotIn("9999", output.getvalue())

    def test_incomplete_and_duplicate_samples_are_rejected(self):
        rows = list(sample_rows())
        for data in (rows[:-1], rows + [rows[-1]]):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                REPORT["summarize"](data)
