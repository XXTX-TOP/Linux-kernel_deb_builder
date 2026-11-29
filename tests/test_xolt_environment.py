from pathlib import Path
import runpy
import unittest

LAB = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/xolt/environment.py"))


class EnvironmentComparisons(unittest.TestCase):
    def test_alternates_order_without_warming_cold_cache_before_measurement(self):
        self.assertEqual(LAB["variants"]("T10", 1), ("sccache-cold", "sccache-warm", "ccache-cold", "ccache-warm"))
        self.assertEqual(LAB["variants"]("T15", 1), LAB["variants"]("T15", 0))
        self.assertEqual(LAB["variants"]("T09", 1), tuple(reversed(LAB["variants"]("T09", 0))))

    def test_reproducibility_requires_both_host_make_and_generated_code(self):
        base = dict(object_sha256="a", disassembly_sha256="b", host_make_sha256="c")
        rows = [dict(detail=base, status="PASS"), dict(detail=dict(base), status="PASS")]
        LAB["validate"]("T16", rows)
        rows[1]["detail"]["host_make_sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "host_make_sha256"):
            LAB["validate"]("T16", rows)

    def test_rejects_identical_binutils_disguised_as_two_variants(self):
        rows = [dict(status="PASS", detail={"binutils": "2.44"})] * 2
        with self.assertRaisesRegex(ValueError, "did not change"):
            LAB["validate"]("T13", rows)
