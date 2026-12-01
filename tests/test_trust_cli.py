"""Check release audits, SBOM subjects and native toolchain provenance through public entry points."""
import importlib.util
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location("fixture_" + name, ROOT / "scripts/trust" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(shutil.which("gpg") and shutil.which("gpgv"), "Requires GnuPG")
class SignedAudit(unittest.TestCase):
    def setUp(self):
        self.audit = load("release")
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        ring = self.root / "signer"
        ring.mkdir(mode=0o700)
        self.enterContext(patch.dict(os.environ, {"GNUPGHOME": str(ring)}))
        self.enterContext(patch.object(self.audit, "PROJECT", self.root))
        self.gpg("--passphrase", "", "--quick-generate-key", "Package inventory fixture", "ed25519", "sign", "1d")
        (self.root / "keys").mkdir()
        (self.root / "keys/release.asc").write_bytes(self.gpg("--armor", "--export"))
        self.source = self.root / "published"
        self.source.mkdir()
        self.tag = "openwrt-feed-v25.12.6-r3"
        self.repository = "Fixture/Kernel"
        self.base = f"https://github.com/{self.repository}/releases/download/{self.tag}/"
        self.package = "xxtx-tool_1.0-r3_aarch64.ipk"
        (self.source / self.package).write_bytes(b"sample native payload")
        feed = dict(format="ipk", target="armsr/armv8", input_packages=[dict(name=self.package)])
        (self.source / "feed.json").write_text(json.dumps(feed))
        (self.source / "network-report.json").write_text('{"status":"fixture"}')
        sums = self.source / "SHA256SUMS"
        sums.write_text("".join(self.audit.sha(p) + "  " + p.name + "\n" for p in sorted(self.source.iterdir())))
        self.sign(sums)
        self.sign(self.source / "feed.json")
        self.url = self.base.replace("/download/", "/tag/").rstrip("/")
        self.catalog = self.root / "catalog.json"
        self.rows = self.assets()
        self.out = self.root / "audit"
        self.real_run = subprocess.run
        self.enterContext(patch.object(subprocess, "run", side_effect=self.download))

    def gpg(self, *args):
        return subprocess.run(["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", *args], check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

    def sign(self, path):
        self.gpg("--output", str(path) + ".sig", "--detach-sign", str(path))

    def assets(self):
        return [dict(name=p.name, size=p.stat().st_size, digest="sha256:" + self.audit.sha(p), state="uploaded",
                     browser_download_url=self.base + p.name) for p in sorted(self.source.iterdir())]

    def download(self, args, **kwargs):
        if args[0] != "curl":
            return self.real_run(args, **kwargs)
        self.assertEqual("-q", args[1])
        self.assertIn("--proto-redir", args)
        name = args[-1].rsplit("/", 1)[1]
        self.assertEqual(self.base + name, args[-1])
        shutil.copyfile(self.source / name, args[args.index("--output") + 1])
        return subprocess.CompletedProcess(args, 0)

    def run_audit(self):
        self.catalog.write_text(json.dumps(dict(tag_name=self.tag, html_url=self.url, published_at="2026-12-01T00:00:00Z",
                                               draft=False, immutable=True, assets=self.rows)))
        with patch.object(sys, "argv", ["release.py", self.repository, self.tag, str(self.out), "--catalog", str(self.catalog)]):
            self.audit.main()

    def test_real_detached_signatures_and_both_sboms_identify_public_subjects(self):
        self.run_audit()
        reports = self.out / "reports"
        audit = json.loads((reports / "release-audit.json").read_text())
        self.assertEqual((True, True, 6, 3), (audit["anonymous"], audit["github_release_immutable"],
                                               audit["github_assets"], audit["signed_assets"]))
        digest = self.audit.sha(self.source / self.package)
        subject, = audit["subjects"]
        self.assertEqual(self.package, subject["file"])
        self.assertEqual(digest, subject["sha256"])
        self.assertEqual("aarch64", subject["arch"])
        self.assertIn(digest + "  " + self.package, (reports / "subjects.SHA256").read_text())
        self.assertEqual((self.source / "SHA256SUMS").read_bytes(), (reports / "release.SHA256SUMS").read_bytes())
        self.assertIn("  network-report.json", (reports / "test-evidence.SHA256").read_text())
        for name in ("release.spdx.json", "release.cdx.json"):
            text = (reports / name).read_text()
            self.assertIn(digest, text)
            self.assertIn("xxtx-tool", text)

    def test_catalog_hash_cannot_override_project_signature_or_grant_an_extra_asset(self):
        asset = self.source / self.package
        asset.write_bytes(b"replaced payload")
        self.rows = self.assets()
        with self.assertRaisesRegex(ValueError, "Signed checksum mismatch"):
            self.run_audit()
        self.assertFalse((self.out / "reports").exists())
        self.out = self.root / "extra"
        (self.source / "extra.file").write_bytes(b"additional")
        self.rows = self.assets()
        with self.assertRaisesRegex(ValueError, "manifest disagree"):
            self.run_audit()
        self.rows[-1]["browser_download_url"] = "https://wrong.example/asset"
        with self.assertRaisesRegex(ValueError, "release asset"):
            self.run_audit()

    def test_empty_or_bad_release_catalog_and_untrusted_pacman_signature(self):
        self.rows = []
        with self.assertRaisesRegex(ValueError, "Missing project-signed"):
            self.run_audit()
        self.rows = self.assets()
        self.rows[0]["digest"] = "sha256:" + "0"*64
        with self.assertRaisesRegex(ValueError, "GitHub digest mismatch"):
            self.run_audit()
        native = self.source / "native.pkg.tar.zst"
        native.write_text("fixture native metadata")
        self.sign(native)
        # The verified release stage created the project-only keyring before the catalog mismatch.
        keyring = self.source.parent / "project-release.gpg"
        shutil.copyfile(self.out / "project-release.gpg", keyring)
        names = {native.name, native.name + ".sig"}
        self.assertEqual(native.name, self.audit.native_signatures(self.source, names)[0]["file"])
        native.write_text("replacement")
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit.native_signatures(self.source, names)


class NativeToolchainSubject(unittest.TestCase):
    def test_requires_successful_native_measurements_matching_artifact_and_commit(self):
        module = load("toolchain")
        repo, run, arch, compiler = "Fixture/Kernel", 133, "arm64", "clang"
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        identity = dict(id=91)
        context = dict(identity, default_branch="triple")
        build = dict(id=run, workflow_id=7, path=".github/workflows/toolchains.yml", conclusion="success",
                     head_branch="triple", head_sha=commit, repository=identity, head_repository=identity, run_attempt=1)
        artifact = dict(id=919, name="toolchain-digest-clang-arm64", expired=False, size_in_bytes=500,
                        workflow_run=dict(id=run, head_sha=commit), digest="sha256:" + "c"*64)
        jobs = [dict(name=n, conclusion="success") for n in ("index", "build (arm64, clang)", "measure (arm64, clang)")]
        digest = "sha256:" + "b"*64
        real_run = subprocess.run
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "native"
            def invoke(cmd, **kwargs):
                if cmd[0] != "bash":
                    return real_run(cmd, **kwargs)
                self.assertEqual(["bash", "scripts/trusted-artifact.sh", "unzip", "919", artifact["digest"], dest], cmd)
                dest.mkdir(exist_ok=True)
                (dest / "clang-arm64.digest").write_text(digest)
                return subprocess.CompletedProcess(cmd, 0)
            def lookup(cmd, *args, **kwargs):
                endpoint = cmd[2]
                responses = {f"repos/{repo}": context, f"repos/{repo}/actions/runs/{run}": build,
                             f"repos/{repo}/actions/workflows/toolchains.yml": dict(id=7),
                             f"repos/{repo}/actions/runs/{run}/artifacts?per_page=100": dict(artifacts=[artifact]),
                             f"repos/{repo}/actions/runs/{run}/attempts/1/jobs?per_page=100": dict(jobs=jobs)}
                return json.dumps(responses[endpoint]).encode()
            with patch.object(subprocess, "check_output", side_effect=lookup), patch.object(subprocess, "run", side_effect=invoke):
                self.assertEqual("ghcr.io/fixture/kernel-toolchain-clang@" + digest, module.resolve(repo, run, arch, compiler, dest))
                jobs.pop()
                with self.assertRaisesRegex(ValueError, "measurement"):
                    module.resolve(repo, run, arch, compiler, dest)
                jobs.append(dict(name="measure (arm64, clang)", conclusion="success"))
                artifact["workflow_run"]["head_sha"] = "a"*40
                with self.assertRaisesRegex(ValueError, "unique live"):
                    module.resolve(repo, run, arch, compiler, dest)
                build["head_repository"] = dict(id=2)
                with self.assertRaisesRegex(ValueError, "official default"):
                    module.resolve(repo, run, arch, compiler, dest)


class AlpineReleaseAudit(unittest.TestCase):
    def test_native_index_metadata_and_public_release_filenames_must_match_for_both_arches(self):
        module = load("release")
        with tempfile.TemporaryDirectory() as directory:
            assets = Path(directory)
            key = "xxtx-alpine.rsa.pub"
            shutil.copyfile(ROOT / "keys" / key, assets / key)
            signed = {key: module.sha(assets / key)}
            catalogs = {}
            for arch in ("aarch64", "x86_64"):
                signed["Packages-" + arch + ".adb"] = "a" * 64
                catalogs[arch] = []
                for name in ("linux-xxtxtop", "linux-xxtx-7-3-7-generic", "linux-xxtx-7-3-7-generic-dev"):
                    row = dict(name=name, version="7.3.7-r3", arch=arch)
                    catalogs[arch].append(row)
                    signed[f"{name}-7.3.7-r3-{arch}.apk"] = "b" * 64
            with patch.object(subprocess, "check_output", side_effect=lambda cmd, **kwargs: json.dumps(catalogs[cmd[-1]])):
                self.assertEqual(6, len(module.inventory(assets, signed, "alpine-v7.3.7-r3")))
                signed["old.apk"] = "c"*64
                with self.assertRaisesRegex(ValueError, "unindexed"):
                    module.inventory(assets, signed, "alpine-v7.3.7-r3")
                del signed["old.apk"]
                catalogs["aarch64"][0]["arch"] = "x86_64"
                with self.assertRaisesRegex(ValueError, "assets disagree"):
                    module.inventory(assets, signed, "alpine-v7.3.7-r3")
            (assets / key).write_text("untrusted")
            with self.assertRaisesRegex(ValueError, "pinned project key"):
                module.inventory(assets, signed, "alpine-v7.3.7-r3")


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "Requires jsonschema")
class OfflineSchemas(unittest.TestCase):
    def test_pinned_digest_and_offline_cross_schema_validation(self):
        import hashlib
        import io
        module = load("validate")
        schema = {"type": "object", "required": ["format"]}
        raw = json.dumps(schema).encode()
        digest = hashlib.sha256(raw).hexdigest()
        with patch.object(module, "urlopen", side_effect=lambda *a, **kw: io.BytesIO(raw)):
            self.assertEqual(schema, module.verified_schema("https://fixture/", "bom", digest))
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                module.verified_schema("https://fixture/", "bom", "a" * 64)
        with tempfile.TemporaryDirectory() as directory:
            sp, cd = Path(directory) / "release.spdx.json", Path(directory) / "release.cdx.json"
            sp.write_text('{"spdxVersion":"SPDX-2.3"}')
            local_uri = "http://cyclonedx.org/schema/jsf-0.82.schema.json"
            def local_schema(base, name, digest):
                self.assertRegex(digest, r"^[a-f0-9]{64}$")
                if name.startswith("bom-"):
                    return {"$ref": local_uri}
                return {"type": "object"}
            with patch.object(module, "verified_schema", side_effect=local_schema):
                for version in ("1.6", "1.7"):
                    cd.write_text(json.dumps({"specVersion": version}))
                    module.validate(sp, cd)
                cd.write_text('{"specVersion":"2.0"}')
                with self.assertRaisesRegex(ValueError, "Unsupported"):
                    module.validate(sp, cd)
            # Unsupported refs must fail locally instead of opening a network connection.
            with self.assertRaisesRegex(Exception, "Unregistered schema reference"):
                module.validate_offline({"$ref": "https://unregistered.example/schema"}, {}, {})
