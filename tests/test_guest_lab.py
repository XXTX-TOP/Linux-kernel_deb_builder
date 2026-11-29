import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("guest_lab_report", ROOT / "scripts/lab/report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class GuestLabTests(unittest.TestCase):
    info = {"arch": "arm64", "kernelrelease": "7.3.6-arm64-xxtxtop"}

    def serial(self, tests=None):
        lines = [f"XXTX_LAB_ID {self.info['kernelrelease']} aarch64"]
        lines.extend(f"XXTX_LAB_TEST\t{name}\t{state}\t3\texit={rc}"
                     for name, state, rc in (tests or [(n, "PASS", 0) for n in report.GUEST]))
        lines.append(f"XXTX_LAB_END {self.info['kernelrelease']} aarch64")
        return "\r\n".join(lines)

    def test_matching_guest_and_individual_results(self):
        cases = report.collect("kernel-selftest", "L3", self.info, self.serial(), "success")
        self.assertEqual({(case["name"], case["status"]) for case in cases},
                         {(n, "PASS") for n in [*report.GUEST, "guest-identity"]})
        self.assertEqual(cases[1]["seconds"], 3)

    def test_rejects_missing_guest_end_and_unexecuted_tests(self):
        truncated = self.serial().splitlines()[0]
        cases = report.collect("kernel-selftest", "L3", self.info, truncated, "failure")
        self.assertTrue(all(case["status"] == "ERROR" for case in cases))

    def test_rejects_duplicate_forged_or_malformed_cases(self):
        first = report.GUEST[0]
        for bad in [[(first, "PASS", 0), (first, "PASS", 0)], [("unknown", "PASS", 0)], [(first, "ok", 0)]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                report.collect("kernel-selftest", "L3", self.info, self.serial(bad), "success")

    def test_distribution_requires_test_evidence_for_each_release_and_preserves_skips(self):
        text = "ubuntu:22.04\tFAIL\t26\tmodule did not build\n"
        cases = report.collect("compatibility", "L3", self.info, text, "success")
        states = {case["name"]: case["status"] for case in cases}
        self.assertEqual(states["ubuntu:22.04"], "FAIL")
        self.assertEqual(states["ubuntu:26.04"], "ERROR")
        self.assertEqual(states["Linux Mint"], "SKIP")

    def test_extended_images_are_selected_for_the_actual_architecture(self):
        text = "Deepin\tPASS\t26\tverified package and module\n"
        rows = report.collect("compatibility", "L4", self.info, text, "success", True)
        states = {case["name"]: case["status"] for case in rows}
        self.assertEqual(states["Deepin"], "PASS")
        self.assertEqual(states["Kali Linux"], "ERROR")
        self.assertEqual(states["Linux Mint"], "SKIP")
        with self.assertRaises(ValueError):
            report.collect("compatibility", "L3", self.info, text, "success")
