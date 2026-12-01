"""Exercise the public index CLI with local release assets and real detached signatures."""
from contextlib import chdir
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
EXPORTER = ROOT / "scripts/formats/public-index.py"
TAG = "formats-v7.3.7-r100"
GH = """#!/bin/sh
set -eu
case "$1" in
    api) cat "$LOCAL_FORMAT_RELEASE/pages.json";;
    release)
        test "$2" = download && test "$3" = formats-v7.3.7-r100 && test "$6" = -D
        target=$7
        shift 7
        while [ "$#" -gt 0 ]; do
            test "$1" = -p
            cp "$LOCAL_FORMAT_RELEASE/$2" "$target/$2"
            shift 2
        done;;
    *) exit 2;;
esac
"""


@unittest.skipUnless(shutil.which("gpg") and shutil.which("gpgv"), "Requires GnuPG")
class PublicIndexCliTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.assets = self.root / "assets"
        self.assets.mkdir()
        self.pub = self.root / "keys"
        self.pub.mkdir()
        ring = self.root / "gnupg"
        ring.mkdir(mode=0o700)
        self.enterContext(patch.dict(os.environ, {"GNUPGHOME": str(ring), "LOCAL_FORMAT_RELEASE": str(self.assets),
                                                  "PATH": str(self.root) + os.pathsep + os.environ["PATH"]}))
        self.enterContext(chdir(self.root))
        cli = self.root / "gh"
        cli.write_text(GH)
        cli.chmod(0o755)
        self.gpg("--passphrase", "", "--quick-generate-key", "Local index fixture", "ed25519", "sign", "1d")
        (self.pub / "release.asc").write_bytes(self.gpg("--armor", "--export"))
        self.repo = "Fixture/Kernel"
        self.output = self.root / "site"
        row = dict(tag_name=TAG, draft=False, prerelease=False, published_at="2026-12-01T04:00:00Z")
        pages = [[dict(row, draft=True), dict(row, prerelease=True), dict(row, tag_name="kernel-v7.3.7-r100")], [row]]
        (self.assets / "pages.json").write_text(json.dumps(pages))
        self.meta = self.root / "metadata"
        for name in ("rpm/amd64/repodata/repomd.xml", "rpm/arm64/repodata/repomd.xml", "pacman/x86_64/xxtx.db"):
            path = self.meta / name
            path.parent.mkdir(parents=True)
            path.write_text("test metadata " + name)
            suffix = ".asc" if name.endswith(".xml") else ".sig"
            self.gpg("--output", str(path) + suffix, "--detach-sign", str(path))
        (self.assets / "formats.json").write_text(json.dumps({"version": "7.3.7", "tag": TAG, "evidence": []}))
        self.archive()
        self.sign()

    def gpg(self, *args):
        return subprocess.run(["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", *args],
                              check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

    def archive(self, extra=None):
        with tarfile.open(self.assets / "repository-metadata.tar.gz", "w:gz") as archive:
            for path in sorted(self.meta.rglob("*")):
                archive.add(path, arcname=str(path.relative_to(self.meta)), recursive=False)
            if extra:
                archive.addfile(tarfile.TarInfo(extra), io.BytesIO())

    def sign(self, extra=""):
        lines = ["0" * 64 + "  kernel-x86_64.rpm"]
        for name in ("formats.json", "repository-metadata.tar.gz"):
            lines.append(hashlib.sha256((self.assets / name).read_bytes()).hexdigest() + "  " + name)
        sums = self.assets / "SHA256SUMS"
        sums.write_text("\n".join(lines) + "\n" + extra)
        self.gpg("--output", str(sums) + ".sig", "--detach-sign", str(sums))

    def export(self):
        with patch.object(sys, "argv", [str(EXPORTER), self.repo, str(self.output)]):
            runpy.run_path(str(EXPORTER), run_name="__main__")

    def test_signed_catalog_matches_native_client_configs_after_repeated_exports(self):
        for _ in range(2):
            self.export()
        result = json.loads((self.output / "api/v1/formats.json").read_text())
        self.assertEqual(1, result["schema_version"])
        item, = result["items"]
        self.assertEqual(TAG, item["tag"])
        self.assertEqual("https://fixture.github.io/Kernel/repos/" + TAG, item["metadata"])
        package, = item["packages"]
        self.assertEqual(item["base"] + "/kernel-x86_64.rpm", package["url"])
        self.assertEqual("0" * 64, package["sha256"])
        published = self.output / "repos" / TAG
        for arch in ("amd64", "arm64"):
            config = (published / f"xxtx-{arch}.repo").read_text()
            self.assertIn("repo_gpgcheck=1\n", config)
            self.assertIn("gpgcheck=1\n", config)
            self.assertIn(f"baseurl={item['metadata']}/rpm/{arch}/", config)
        self.assertIn("SigLevel = Required DatabaseRequired", (published / "pacman.conf").read_text())

    def test_tampering_out_of_tree_members_and_ambiguous_manifests(self):
        checks = self.assets / "SHA256SUMS"
        checks.write_text(checks.read_text().replace("kernel-x86_64.rpm", "modified.rpm"))
        with self.assertRaises(subprocess.CalledProcessError):
            self.export()
        self.sign("0" * 64 + "  kernel-x86_64.rpm\n")
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.export()
        self.sign()
        info = self.assets / "formats.json"
        info.write_text(info.read_text().replace("7.3.7", "7.3.8"))
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            self.export()
        self.sign()
        with self.assertRaisesRegex(ValueError, "tag identity"):
            self.export()
        info.write_text(info.read_text().replace("7.3.8", "7.3.7"))
        self.archive("../outside")
        self.sign()
        with self.assertRaisesRegex(ValueError, "metadata member"):
            self.export()
        self.assertFalse((self.output / "api/v1/formats.json").exists())

    def test_individual_repository_signature_is_required_under_signed_catalog(self):
        (self.meta / "rpm/arm64/repodata/repomd.xml").write_text("replacement metadata")
        self.archive()
        self.sign()
        with self.assertRaises(subprocess.CalledProcessError):
            self.export()
        self.assertFalse((self.output / "api/v1/formats.json").exists())
