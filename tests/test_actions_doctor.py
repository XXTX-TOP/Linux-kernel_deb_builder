import importlib.util
import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("actions_doctor", ROOT / "scripts/xao/doctor.py")
doctor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doctor)


def source():
    repo = {"full_name": "owner/repo"}
    return dict(id=100, repository=repo, head_repository=repo, head_branch="triple", head_sha="a" * 40,
                status="completed", conclusion="failure", event="push", run_attempt=1, path=".github/workflows/ci.yml")


def job(step="Install locked Python analysis tools", conclusion="failure"):
    return dict(id=234, name="check", conclusion=conclusion, steps=[dict(name=step, conclusion=conclusion)])


class Doctor(unittest.TestCase):
    def test_reason_precedence_and_safe_fields(self):
        fixtures = [
            (["W: Failed to fetch https://archive.ubuntu.com/ HTTP 503"], "apt-network"),
            (["curl: (6) Could not resolve host: cdn.kernel.org"], "source-network"),
            (["failed to access ghcr.io: i/o timeout"], "registry-network"),
            (["ccache: error: corrupt metadata"], "cache"),
            (["Connection timed out", "lib/test.c:91:3: fatal error: bad argument"], "compiler"),
            (["Connection reset by peer", "gpg: BAD signature from publisher"], "source-integrity"),
            (["Disk error: No space left on device"], "disk"), (["oom-kill: task=cc1"], "memory"),
            (["qemu-system-aarch64: failed to find romfile"], "qemu"),
            (["# not ok 12 - storage"], "test"),
            (["make[2]: *** [scripts/Makefile.build:53: drivers/usb.o] Error 1"], "compiler"),
            (["##[group]Run echo Connection timed out"], "unknown"),
            (["##[error]Process completed with exit code 1."], "unknown"),
        ]
        for lines, expected in fixtures:
            with self.subTest(expected=expected):
                self.assertEqual(doctor.diagnose(job(), lines)["category"], expected)
        diag = doctor.diagnostic("net/net.c:91:3: warning: password=hidden")
        self.assertEqual((diag["file"], diag["line"], diag["column"], diag["severity"]), ("net/net.c", 91, 3, "warning"))
        self.assertNotIn("hidden", diag["message"])
        for result, category in [("cancelled", "cancelled"), ("timed_out", "timeout")]:
            self.assertEqual(doctor.diagnose(job(conclusion=result), ["Connection timed out"])["category"], category)

    def test_eligible_leaf_and_strict_boundaries(self):
        run = source()
        self.assertEqual(doctor.validate(run, "owner/repo", "triple", 100), "ci.yml")
        diag = doctor.diagnose(job(), ["Failed: Temporary failure resolving repository"])
        self.assertEqual(doctor.retry_candidate(run, [diag]), 234)
        for changed in [dict(event="schedule"), dict(run_attempt=2), dict(conclusion="cancelled"),
                        dict(path=".github/workflows/build.yml"), dict(path=".github/workflows/xolt-source.yml")]:
            self.assertIsNone(doctor.retry_candidate(dict(run, **changed), [diag]))
        for changed in [dict(failed_step="Run Python unit tests"), dict(category="compiler"), dict(name="publish")]:
            self.assertIsNone(doctor.retry_candidate(run, [dict(diag, **changed)]))
        self.assertIsNone(doctor.retry_candidate(run, [diag, diag]))
        for changed in [dict(id=101), dict(event="pull_request"), dict(event="merge_group"), dict(head_branch="test"),
                        dict(path=".github/workflows/unknown.yml"), dict(status="in_progress"),
                        dict(head_repository={"full_name": "fork/repo"})]:
            with self.assertRaises(ValueError):
                doctor.validate(dict(run, **changed), "owner/repo", "triple", 100)

    @patch.dict(os.environ, GITHUB_REPOSITORY="owner/repo", DEFAULT_BRANCH="triple")
    def test_retry_revalidates_workflow_and_original_job(self):
        run = source()
        diag = doctor.diagnose(job(), ["Connection timed out"])
        report = dict(source_run_id=100, source_attempt=1, retry_job_id=234, jobs=[diag], commit=run["head_sha"])
        with patch.object(doctor, "gh", return_value=dict(run, status="in_progress")) as api:
            self.assertIn("already restarted", doctor.apply_retry(report))
            self.assertEqual(api.call_count, 1)
        with patch.object(doctor.subprocess, "check_output", return_value="a"), patch.object(
                doctor, "gh", side_effect=[run, {"sha": "b"}]) as api:
            self.assertIn("differs", doctor.apply_retry(report))
            self.assertEqual(api.call_count, 2)
        actual = dict(run_id=100, status="completed", conclusion="failure")
        with patch.object(doctor.subprocess, "check_output", return_value="a"), patch.object(
                doctor, "gh", side_effect=[run, {"sha": "a"}, actual, None]) as api:
            self.assertIn("Requested one retry", doctor.apply_retry(report))
            api.assert_called_with("repos/owner/repo/actions/jobs/234/rerun", method="POST")

    def test_matchers_support_upstream_file_locations(self):
        rules = {entry["owner"]: entry["pattern"][0]
                 for entry in json.loads((ROOT / ".github/matchers/kernel.json").read_text())["problemMatcher"]}
        for name, line, file, row in [
            ("gcc-clang", "mm/memory.c:221:7: error: incomplete type", "mm/memory.c", "221"),
            ("gcc-clang", "lib/test.c:61: fatal error: missing header", "lib/test.c", "61"),
            ("kbuild", "make[3]: *** [scripts/Makefile.build:261: mm/page.o] Error 1", "scripts/Makefile.build", "261"),
        ]:
            rule = rules["xao-" + name]
            m = re.search(rule["regexp"], line)
            self.assertEqual((m[rule["file"]], m[rule["line"]]), (file, row))


if __name__ == "__main__":
    unittest.main()
