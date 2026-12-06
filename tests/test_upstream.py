"""Keep the public resolver, source downloader and signing policy in agreement."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.kernel_builder.upstream import KernelRelease, KernelVersion, LINUS, SourceKind, resolve, verified_signer

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lookup", ROOT / "get-newest-version.py")
lookup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lookup)
GREG = "647F28654894E3BD457199BE38DBBDC86092693E"
URL = "https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.6.tar.xz"


def status(signing, primary=None):
    fields = ["[GNUPG:]", "VALIDSIG", signing, "2026-11-23", "1795419900", "0", "4", "0", "1", "10", "00"]
    if primary is not None:
        fields.append(primary)
    return " ".join(fields)


class UpstreamPolicyTests(unittest.TestCase):
    def test_release_supports_named_and_legacy_tuple_access(self):
        feed = {"latest_stable": {"version": "7.3.6"}, "releases": [
            {"moniker": "stable", "version": "7.3.6", "source": URL},
            {"moniker": "linux-next", "version": "next-20261127", "source": None}]}
        release = resolve(feed, "stable")
        version, source = release
        self.assertEqual((version, source), (release[0], release.source))
        self.assertEqual(release.source_kind(), SourceKind.TARBALL)
        self.assertEqual(KernelVersion.parse("7.3.6").ordering, (7, 3, 6))

    def test_reject_noncanonical_url_before_downloading(self):
        for url in (URL + "?mirror=1", URL + "#fragment", URL.replace("v7.x", "v6.x"),
                    URL.replace("kernel.org", "kernel.org:443"), URL.replace("cdn.", "www."),
                    URL.replace("https://", "https://user@"), URL.replace("/pub", "/alternate/../pub"),
                    URL.replace("7.3.6.tar", "7.3.5.tar"), URL.replace(".xz", ".gz")):
            with self.subTest(url=url), self.assertRaises(ValueError):
                KernelRelease("7.3.6", url).source_kind()
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run(["bash", str(ROOT / "scripts/verified-source.sh"), "7.3.6",
                                URL.replace("v7.x", "v6.x"), tmp], capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_rc_transport_is_signed_git_tag_only(self):
        version = "7.4-rc4"
        self.assertEqual(KernelRelease(version, f"https://git.kernel.org/torvalds/t/linux-{version}.tar.gz").source_kind(),
                         SourceKind.GIT_TAG)
        with self.assertRaises(ValueError):
            KernelRelease(version, URL.replace("7.3.6", version)).source_kind()
        with self.assertRaises(ValueError):
            KernelVersion.parse("7.3.6-rc1")

    def test_approved_signer_and_subkey(self):
        self.assertEqual(verified_signer(status(GREG), SourceKind.TARBALL), GREG)
        self.assertEqual(verified_signer(status("A" * 40, LINUS), SourceKind.GIT_TAG), LINUS)
        with self.assertRaises(ValueError):
            verified_signer(status(GREG), SourceKind.GIT_TAG)

    def test_reject_bad_or_ambiguous_signatures(self):
        for invalid in ("", "[GNUPG:] GOODSIG 0000000000000000 Linus", status("B" * 40),
                        "[GNUPG:] VALIDSIG " + GREG, status(GREG) + "\n" + status("C" * 40)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                verified_signer(invalid, SourceKind.TARBALL)
        for code in ("EXPKEYSIG", "REVKEYSIG", "EXPSIG", "BADSIG", "ERRSIG", "NO_PUBKEY", "NODATA"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                verified_signer(status(GREG) + f"\n[GNUPG:] {code} 0123456789", SourceKind.TARBALL)

    def test_downloader_does_not_extract_a_wrongly_signed_tarball(self):
        # Exercise the shell boundary: a cryptographically valid signature
        # made by an unpinned key must still fail before tar is invoked.
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            binaries = Path(tmp) / "bin"
            work.mkdir()
            binaries.mkdir()
            stubs = {
                "curl": 'while [ "$1" != "-o" ]; do url=$1; shift; done; echo "$url" > "$2"',
                "gpg": (ROOT / "tests/fixtures/maintainer-gpg.sh").read_text(),
                "git": 'case " $* " in *" verify-tag "*) exit 43;; esac',
                "xz": 'printf archive',
                "tar": 'touch "$EXTRACTED"',
            }
            for name, body in stubs.items():
                program = binaries / name
                program.write_text("#!/bin/sh\n" + body + "\n")
                program.chmod(0o755)
            marker = Path(tmp) / "extracted"
            env = dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ["PATH"],
                       SIGNATURE_STATUS=status("A" * 40), EXTRACTED=str(marker), SOURCE_CACHE=str(work))
            result = subprocess.run(["bash", str(ROOT / "scripts/verified-source.sh"), "7.3.6", URL, str(work)],
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("[E2003]", result.stderr)
            self.assertIn("approved kernel.org release key", result.stderr)
            wrong_key = subprocess.run(["bash", str(ROOT / "scripts/verified-source.sh"), "7.3.6",
                                        "https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.6.tar.xz", str(work)],
                                       env=dict(env, TEST_KEY_FINGERPRINT="0" * 40), capture_output=True, text=True)
            self.assertNotEqual(wrong_key.returncode, 0)
            self.assertIn("unexpected maintainer key fingerprint", wrong_key.stderr)
            self.assertFalse(marker.exists())

            for version, source, exit_code in (("7.3.6", URL, 42), ("7.4-rc4",
                    "https://git.kernel.org/torvalds/t/linux-7.4-rc4.tar.gz", 43)):
                with self.subTest(version=version):
                    run_dir = Path(tmp) / version
                    run_dir.mkdir()
                    result = subprocess.run(["bash", str(ROOT / "scripts/verified-source.sh"), version,
                                             source, str(run_dir)], env=dict(env, GPG_EXIT="42"),
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, exit_code)
                    self.assertIn("[E2003]", result.stderr)
                    self.assertFalse(marker.exists())

    def test_lookup_failure_has_error_code_and_no_partial_output(self):
        result = subprocess.run([sys.executable, str(ROOT / "get-newest-version.py"),
                                 "exact", "--version", "6.12.30-rc1"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[E2001]", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_numeric_channel_uses_stdout_only(self):
        feed = {"latest_stable": {"version": "7.3.6"}, "releases": [
            {"moniker": "stable", "version": "7.3.6", "source": URL}]}
        with patch.object(sys, "argv", ["get-newest-version.py", "1"]), \
             patch.object(lookup, "urlopen", return_value=io.BytesIO(json.dumps(feed).encode())), \
             patch.object(Path, "write_text", side_effect=AssertionError("shared filesystem write")), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            lookup.main()
        self.assertEqual(output.getvalue(), f"Version:7.3.6\nUrl:{URL}\n")

    def test_snapshot_replaces_symlink_without_modifying_its_target(self):
        with tempfile.TemporaryDirectory() as dirname:
            target = Path(dirname) / "unrelated-file"
            target.write_text("untouched")
            snapshot = Path(dirname) / "stable.txt"
            snapshot.symlink_to(target)
            lookup.write_snapshot(snapshot, "7.3.6")
            self.assertEqual(target.read_text(), "untouched")
            self.assertFalse(snapshot.is_symlink())
            self.assertEqual(snapshot.read_text(), "7.3.6")
