import runpy
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch


PUBLIC_APT = runpy.run_path(str(Path(__file__).parents[1] / "scripts/public-apt.py"))
RESOLVE = PUBLIC_APT["resolve"]


class PublicAptTest(unittest.TestCase):
    @patch("subprocess.run")
    def test_api_uses_only_http_404_for_first_release(self, run):
        for status in (404, 403, 503):
            run.return_value = subprocess.CompletedProcess(["gh", "api"], 1,
                                                         stdout=f"HTTP/2.0 {status} status\nHeader: value\r\n\r\n{{}}".encode())
            if status == 404:
                self.assertIsNone(PUBLIC_APT["public_release"]("a/b", "latest"))
            else:
                with self.assertRaises(subprocess.CalledProcessError):
                    PUBLIC_APT["public_release"]("a/b", "latest")

    def test_old_tag_and_rolling_latest_are_independent(self):
        tag, latest = "kernel-v7.3.5-r15", "kernel-v7.3.6-r18"
        rows = {"latest": latest, "tags/" + tag: tag}
        self.assertEqual(RESOLVE("a/b", tag, lambda _, path: rows[path]), (tag, latest))
        self.assertEqual(RESOLVE("a/b", "", lambda _, path: rows[path]), (latest, latest))

    def test_first_public_release_and_failed_lookups(self):
        self.assertEqual(RESOLVE("a/b", "", lambda *_: None), ("", ""))
        with self.assertRaises(ValueError):
            RESOLVE("a/b", "kernel-v7.3.5-r15", lambda *_: None)
        with self.assertRaises(ValueError):
            RESOLVE("a/b", "../other", lambda *_: self.fail("invalid tag must be rejected first"))
        def failing_lookup(repo, path):
            raise OSError("unavailable")
        with self.assertRaises(OSError):
            RESOLVE("a/b", "", failing_lookup)
