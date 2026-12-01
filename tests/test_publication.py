"""Exercise trusted tag lookup, signed release indexes and failure cleanup."""
import hashlib
import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("published", ROOT / "src/kernel_builder/published.py")
published = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(published)
SHA = "a" * 40


class ReleaseIndexTests(unittest.TestCase):
    def test_public_download_uses_https_and_rejects_globs_or_parent_paths(self):
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "200")) as fetch:
            published.download_records("test/repo", "kernel-v7.3.6-r4", Path("."), ["linux+fixture.deb"])
            self.assertIn("linux%2Bfixture.deb", fetch.call_args.args[0][-1])
            for name in ("../escape", "linux-image-*", "--flag"):
                with self.assertRaises(ValueError):
                    published.download_records("test/repo", "kernel-v7.3.6-r4", Path("."), [name])
            self.assertEqual(fetch.call_count, 1)

    def test_expired_redirect_retries_the_same_exact_file_with_a_fresh_url(self):
        replies = [subprocess.CompletedProcess([], 22, "618"), subprocess.CompletedProcess([], 0, "200")]
        with patch.object(subprocess, "run", side_effect=replies) as fetch:
            published.download_records("test/repo", "kernel-v7.3.6-r4", Path("."), ["kernel-amd64.config"])
        first, retry = [call.args[0] for call in fetch.call_args_list]
        self.assertEqual(first[:-1], retry[:-1])
        self.assertTrue(retry[-1].startswith(first[-1] + "?refresh="))

    def index(self, root, tested_commit=SHA):
        digests = {}
        for name in ["Packages", "Packages.gz", "Release", "Release.gpg", "InRelease",
                     "xxtx-linux-kernel.gpg", "xkernel_7.3.6-4_all.deb"]:
            digests[name] = "0" * 64
        for arch in published.ARCHITECTURES:
            info = {"version": "7.3.6", "kernelrelease": "7.3.6-xxtx", "arch": arch, "profile": "generic",
                    "deb_version": "7.3.6-3", "qemu_boot_passed": True, "compatibility_passed": True,
                    "tested_commit": tested_commit}
            path = root / f"build-info-{arch}.json"
            path.write_text(json.dumps(info))
            digests[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            for name in [f"kernel-{arch}.config", f"features-{arch}.tsv", f"compatibility-{arch}.log",
                         f"boot-{arch}.log", f"linux-xxtxtop-desktop_7.3.6-4_{arch}.deb",
                         f"linux-image-7.3.6-xxtx_7.3.6-3_{arch}.deb", f"linux-headers-7.3.6-xxtx_7.3.6-3_{arch}.deb"]:
                digests[name] = "0" * 64
        (root / "SHA256SUMS.sig").write_bytes(b"fixture")
        (root / "SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k, v in digests.items()))

    def test_signed_native_records_match_tag_and_exact_package_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.index(root)
            self.assertTrue(published.verified_index(root, "7.3.6", "4", SHA))
            self.assertFalse(published.verified_index(root, "7.3.6", "4", "b" * 40))
            manifest = root / "SHA256SUMS"
            original = manifest.read_text()
            for bad in (original + original.splitlines()[0] + "\n", original.replace("linux-headers", "wrong"),
                        original.replace("0" * 64, "invalid"), original.replace("Packages.gz", "missing")):
                manifest.write_text(bad)
                self.assertFalse(published.verified_index(root, "7.3.6", "4", SHA))
            manifest.write_text(original)
            (root / "build-info-arm64.json").write_text("{}")
            self.assertFalse(published.verified_index(root, "7.3.6", "4", SHA))

    def test_published_signature_and_github_digests_are_both_required(self):
        directory = ROOT / "tests/fixtures/kernel-v7.3.7-r1138"
        sums = {name: digest for digest, name in
                (line.split("  ") for line in (directory / "SHA256SUMS").read_text().splitlines())}
        for name in ("SHA256SUMS", "SHA256SUMS.sig"):
            sums[name] = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        assets = [{"name": name, "state": "uploaded", "size": 1, "digest": f"sha256:{digest}"}
                  for name, digest in sums.items()]
        item = {"tag_name": directory.name, "assets": assets}
        commit = json.loads((directory / "build-info-amd64.json").read_text())["tested_commit"]

        def fetch(repository, tag, root, names):
            self.assertEqual(tag, directory.name)
            for name in names:
                shutil.copyfile(directory / name, root / name)

        with patch.object(published, "download_records", side_effect=fetch):
            args = (item, "7.3.7", "1138", commit, "XXTX-TOP/Linux-kernel_deb_builder")
            self.assertEqual(published.signed_assets(*args), set(sums))
            assets[0]["digest"] = "sha256:" + "0" * 64
            self.assertEqual(published.signed_assets(*args), set())

    def test_signed_release_discards_missing_records_before_downloading(self):
        with patch.object(published, "download_records") as fetch:
            self.assertEqual(published.signed_assets({"assets": []}, "7.3.7", "1", SHA, "test/repo"), set())
            fetch.assert_not_called()

    def test_tag_resolution_rejects_unpeeled_objects_and_failed_lookups(self):
        for code, output, expected in ((0, SHA, SHA), (0, "refs/tags/example", None), (128, "", None)):
            with self.subTest(code=code), patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                    [], code, stdout=output)) as invoke:
                self.assertEqual(published.tag_commit("kernel-v7.3.7-r1138"), expected)
                self.assertEqual(invoke.call_args.args[0][-1], "refs/tags/kernel-v7.3.7-r1138^{commit}")

    @patch.dict(os.environ, GITHUB_REPOSITORY="test/repo")
    def test_pagination_and_api_failure(self):
        item = {"draft": False, "prerelease": False, "tag_name": "kernel-v7.3.6-r4", "target_commitish": "triple"}
        with patch.object(subprocess, "check_output", return_value=json.dumps([[], [item]])), \
                patch.object(published, "tag_commit", return_value=None), patch.object(published, "signed_assets") as verify:
            self.assertEqual(published.find_release("7.3.6"), (None, None, set()))
            verify.assert_not_called()
        with patch.object(subprocess, "check_output", side_effect=subprocess.CalledProcessError(1, "gh")):
            with self.assertRaises(subprocess.CalledProcessError):
                published.find_release("7.3.6")

    def test_diagnostic_failure_does_not_replace_build_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            work.mkdir()
            result = subprocess.run(["bash", "-c", 'source "$1"; collect_diagnostics() { return 77; }; cleanup 42 "$2" "$3" E3002',
                                     "_", str(ROOT / "build_action.sh"), str(work), tmp], capture_output=True)
            self.assertEqual(result.returncode, 42)
            self.assertFalse(work.exists())

    def test_release_api_failure_never_creates_or_edits_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SHA256SUMS.sig").write_bytes(b"test")
            gh = root / "gh"
            gh.write_text('#!/bin/sh\necho "$*" >> "$CALL_LOG"\nexit 9\n')
            gh.chmod(0o755)
            log = root / "calls"
            result = subprocess.run(["bash", str(ROOT / "packaging/publish-release.sh"), tmp, "7.3.6", "1"],
                                    env={**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "GITHUB_SHA": SHA,
                                         "GITHUB_REPOSITORY": "test/repo", "CALL_LOG": str(log)}, capture_output=True)
            self.assertEqual(result.returncode, 9)
            self.assertEqual(len(log.read_text().splitlines()), 1)
            self.assertIn("api --paginate", log.read_text())
