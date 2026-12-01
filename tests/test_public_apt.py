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

    def test_rate_limited_public_cli_retries_only_within_bounded_budget(self):
        from contextlib import redirect_stdout
        import io
        import json
        import sys
        import time
        source = Path(__file__).resolve().parents[1] / "scripts/public-apt.py"
        tag = "kernel-v7.3.7-r3"
        record = dict(tag_name=tag, published_at="2026-12-01", html_url="https://github.com/o/r/releases/tag/" + tag,
                      draft=False, prerelease=False)
        def response(status, headers, payload=b""):
            return subprocess.CompletedProcess([], int(status != 200),
                                               (f"HTTP/2 {status}\r\n" + headers + "\r\n\r\n").encode() + payload)
        ok = response(200, "", json.dumps(record).encode())
        denied = response(403, "X-RateLimit-Remaining: 0\r\nX-RateLimit-Reset: 1020")
        with patch.object(subprocess, "run", side_effect=[denied, ok, ok]), patch.object(time, "sleep") as sleep, \
                patch.object(time, "time", return_value=1000), patch.object(sys, "argv", [str(source), "o/r", tag]), \
                redirect_stdout(io.StringIO()) as out:
            runpy.run_path(str(source), run_name="__main__")
            self.assertEqual([f"fixed={tag}", f"rolling={tag}"], out.getvalue().splitlines())
            sleep.assert_called_once_with(21)
        with patch.object(subprocess, "run", return_value=response(429, "Retry-After: 350")), \
                patch.object(time, "sleep") as sleep, self.assertRaisesRegex(RuntimeError, "350s"):
            PUBLIC_APT["public_release"]("o/r", "latest")
        sleep.assert_not_called()
        with patch.object(subprocess, "run", return_value=response(200, "", json.dumps(dict(record, draft=True)).encode())), \
                self.assertRaisesRegex(ValueError, "public release"):
            PUBLIC_APT["public_release"]("o/r", "latest")
