import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lab_records import report_rows  # noqa: E402

LOOKUP = runpy.run_path(str(ROOT / "scripts/public-apt.py"))["public_release"]


class FaultTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("yaml"), "Workflow tests use PyYAML")
    def test_public_client_report_reaches_the_lab_on_success_and_failure(self):
        import yaml

        steps = yaml.safe_load((ROOT / ".github/workflows/formats-public.yml").read_text())["jobs"]["clients"]["steps"]
        report = next(step for step in steps if step.get("name") == "Record the public client's outcome")
        upload = steps[-1]["with"]
        self.assertTrue(upload["name"].startswith("lab-report-"))
        self.assertEqual(upload["path"], "report/report.json")
        run = dict(id=1, sha="a" * 40, url="run", started_at="2026-12-01T00:00:00Z")
        for outcome, version, expected in (("success", "7.3.7", "PASS"), ("failure", "", "FAIL"),
                                            ("cancelled", "", "ERROR")):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as tmp:
                env = dict(os.environ, ARCH="arm64", PLATFORM="openEuler", RESULT=outcome,
                           STARTED="", TAG="formats-v7.3.7-r1", VERSION=version, KERNEL="")
                subprocess.run(["bash", "-e", "-c", report["run"]], cwd=tmp, env=env, check=True)
                files = {"report.json": (Path(tmp) / upload["path"]).read_text()}
                row, = report_rows(files, run, {"url": "artifact"})
                self.assertEqual((row["name"], row["arch"], row["version"], row["status"]),
                                 ("openEuler", "arm64", version, expected))

    def test_api_backoff_before_a_second_get(self):
        limited = subprocess.CompletedProcess(["gh"], 1, stdout=b"HTTP/2 429 Limited\r\nRetry-After: 2\r\n\r\n{}")
        absent = subprocess.CompletedProcess(["gh"], 1, stdout=b"HTTP/2 404 Not found\r\n\r\n{}")
        with patch("subprocess.run", side_effect=[limited, absent]) as get, patch("time.sleep") as pause:
            self.assertIsNone(LOOKUP("sample/repo", "latest"))
            pause.assert_called_once_with(2)
            self.assertEqual(get.call_count, 2)

    def test_source_timeout_uses_mirror_and_corrupt_archive_prevents_extract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "work"
            work.mkdir()
            (work / "linux").mkdir()
            stubs = {"curl": """while [ "$1" != "-o" ]; do url=$1; shift; done
echo "$url" >> "$STUB_LOG"
case "$url" in
    https://www.kernel.org/.well-known/*|https://cdn.kernel.org/*.tar.xz) exit 28 ;;
    *) echo "$url" > "$2" ;;
esac """, "gpg": (ROOT / "tests/fixtures/maintainer-gpg.sh").read_text(), "tar": "touch \"$EXTRACTED\""}
            for name, body in stubs.items():
                (root / name).write_text("#!/bin/sh\n" + body + "\n")
                (root / name).chmod(0o755)
            source = "https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.6.tar.xz"
            env = {**os.environ, "STUB_LOG": str(root / "calls"), "EXTRACTED": str(root / "extracted"),
                   "PATH": f"{root}:{os.environ['PATH']}"}
            proc = subprocess.run(["bash", ROOT / "scripts/verified-source.sh", "7.3.6", source, work], env=env,
                                  capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            urls = (root / "calls").read_text().splitlines()
            self.assertTrue(any(url.startswith("https://keyserver.ubuntu.com/") for url in urls))
            self.assertIn(source.replace("cdn.kernel.org", "mirrors.edge.kernel.org"), urls)
            self.assertFalse((root / "extracted").exists())

    def test_low_disk_rejects_build_before_source_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for name, cmd in {"dpkg": "echo amd64", "df": "echo 'fs 9999999 9999000 999 99% /'"}.items():
                (path/name).write_text("#!/bin/sh\n" + cmd + "\n")
                (path/name).chmod(0o755)
            proc = subprocess.run(["bash", ROOT/"build_action.sh", "7.3.6", "https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.6.tar.xz"],
                                  env={**os.environ, "EXPECTED_ARCH": "amd64", "PATH": f"{tmp}:{os.environ['PATH']}"},
                                  capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("8 GiB", proc.stderr)

    def test_failed_draft_upload_can_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            assets = folder / "assets"
            assets.mkdir()
            (assets / "SHA256SUMS.sig").write_text("test signature placeholder")
            stub = folder / "gh"
            stub.write_text("""#!/bin/sh
echo "$*" >> "$STUB_FOLDER/calls"
case "$1 $2 $*" in
  'api --paginate '*--slurp*) echo '[[{"tag_name":"kernel-v7.3.6-r1","id":42,"draft":true}]]';;
  'api --paginate '*'/assets?'*) (cd "$STUB_FOLDER/assets" && sha256sum -- *);;
  'api '*matching-refs*) echo 'refs/tags/kernel-v7.3.6-r1';;
  'api '*commits*) echo "$GITHUB_SHA";;
  'release upload '*) if [ -e "$STUB_FOLDER/retry" ]; then exit 0; else exit 56; fi;;
  'release view '*) echo 42;;
  'api --include '*) echo 'HTTP/2.0 404 Not found'; exit 1;;
  'release edit '*) exit 0;;
  *) exit 43;;
esac
""")
            stub.chmod(0o755)
            env = {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "STUB_FOLDER": tmp,
                   "GITHUB_SHA": "a"*40, "GITHUB_REPOSITORY": "fixture/repo"}
            cmd = ["bash", ROOT/"packaging/publish-release.sh", assets, "7.3.6", "1"]
            first = subprocess.run(cmd, env={**env, "LC_ALL": "C"}, capture_output=True, text=True, errors="replace")
            self.assertEqual(first.returncode, 56, first.stderr)
            self.assertNotIn("release edit", (folder/"calls").read_text())
            (folder/"retry").touch()
            second = subprocess.run(cmd, env={**env, "LC_ALL": "C"}, capture_output=True, text=True, errors="replace")
            self.assertEqual(second.returncode, 0, second.stderr)
            history = (folder/"calls").read_text()
            self.assertIn("release edit", history)
            self.assertNotIn("release create", history)

    def test_lab_preserves_skip_and_error_and_rejects_unknown(self):
        report = dict(schema_version=1, suite="compatibility", tests=[dict(name="KVM", status="SKIP", detail="No device"),
                                                                    dict(name="guest", status="ERROR")])
        run = dict(id=2, sha="a"*40, url="run", started_at="time")
        self.assertEqual(report_rows({},run,{"url":"artifact"}), [])
        rows = report_rows({"report.json": json.dumps(report)}, run, {"url":"artifact"})
        self.assertEqual([r["status"] for r in rows], ["SKIP", "ERROR"])
        report["tests"][0]["status"] = "queued"
        with self.assertRaises(ValueError):
            report_rows({"report.json": json.dumps(report)}, run, {"url":"artifact"})
