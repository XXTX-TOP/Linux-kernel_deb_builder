import fnmatch
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


versions = module("versions", "get-newest-version.py")
installer = module("installer", "installandremove.py")
planner = module("planner", "scripts/plan-builds.py")


def release(moniker, version, eol=False):
    name = f"linux-{version}.tar.xz"
    return dict(moniker=moniker, version=version, iseol=eol, source=f"https://cdn.kernel.org/pub/linux/kernel/v{version.split('.')[0]}.x/{name}")


class ReleaseTests(unittest.TestCase):
    def test_new_major_stable_and_numeric_lts_order(self):
        feed = {"latest_stable": {"version": "8.0"}, "releases": [
            release("mainline", "8.0"), release("longterm", "6.9.100"),
            release("longterm", "6.11.90", True), release("longterm", "6.10.1")]}
        self.assertEqual(versions.resolve(feed, "stable")[0], "8.0")
        self.assertEqual(versions.resolve(feed, "longterm")[0], "6.10.1")

    def test_rejects_mismatched_archive(self):
        row = release("stable", "7.3.6")
        row["source"] = row["source"].replace("7.3.6", "7.3.5")
        with self.assertRaises(ValueError):
            versions.resolve({"latest_stable": row, "releases": [row]}, "stable")

    def test_purge_requires_an_exact_inactive_pair(self):
        pair = ("linux-image-7.3.6-test", "linux-headers-7.3.6-test")
        for action, headers, running in (("typo", pair[1], "7.2"), ("purge", pair[1], "7.3.6-test"),
                                         ("purge", "--allow-remove-essential", "7.2")):
            with self.assertRaises(ValueError):
                installer.apt_arguments(action, pair[0], headers, running)
        self.assertEqual(installer.apt_arguments("purge", *pair, "7.2"), ["apt", "purge", "--", *pair])

    @patch.dict("os.environ", GITHUB_REPOSITORY="owner/repo", GITHUB_REF_NAME="triple")
    @patch("subprocess.check_output", return_value=b'[[{"draft":true,"prerelease":false}]]')
    def test_unpublished_release_is_rebuilt(self, _):
        self.assertEqual(len(planner.plan("7.3.6", "all", incremental=True)["include"]), 2)

class MatrixTests(unittest.TestCase):
    def test_formal_release_tracks_gate_inputs_and_skips_independent_desktop_trials(self):
        workflow = (ROOT / ".github/workflows/build.yml").read_text().split("  workflow_dispatch:", 1)[0]
        triggers = [s.strip()[2:] for s in workflow.split("    paths:", 1)[1].splitlines() if s.strip()]
        for paths in (triggers, planner.DISTRIBUTION):
            def matches(name):
                return any(fnmatch.fnmatchcase(name, pattern) or name.startswith(pattern.rstrip("/") + "/")
                           for pattern in paths)

            for name in ("scripts/lab/guest-init.sh", "scripts/lab/guest-xdp.c", "scripts/validated_artifacts.py",
                         "scripts/lab/distributions.txt", "scripts/lab/report.py", "scripts/lab/kunit.config"):
                self.assertTrue(matches(name), name)
            for name in ("scripts/lab/installed-media.sh", "scripts/lab/distro-vm.sh"):
                self.assertFalse(matches(name), name)

    def test_publication_transport_revalidates_packages_without_recompiling_them(self):
        files = ["src/kernel_builder/published.py", "scripts/reuse-release.sh"]
        self.assertTrue(set(files) <= set(planner.DISTRIBUTION))
        self.assertFalse(any(item.startswith(path) for path in planner.COMMON for item in files))
        self.assertIn("src/kernel_builder/upstream.py", planner.COMMON)

    def test_manual_request_uses_only_selected_architecture(self):
        self.assertEqual(planner.plan("7.3.6", "arm64")["include"], [
            {"arch":"arm64", "runner":"ubuntu-24.04-arm", "reuse":""}])

    @patch.object(planner, "unchanged", side_effect=lambda sha, paths: "config" not in paths)
    @patch.object(planner, "find_release", return_value=(
        "kernel-v7.3.6-r1", "a"*40,
        {"compatibility-amd64.log", "compatibility-arm64.log"}))
    def test_only_one_arch_needs_recompilation(self, previous, unchanged):
        targets = planner.plan("7.3.6", "all", incremental=True)["include"]
        self.assertEqual([(j["arch"],j["reuse"]) for j in targets],
                         [("amd64",""), ("arm64","kernel-v7.3.6-r1")])

    @patch.object(planner, "unchanged", return_value=True)
    @patch.object(planner, "find_release", return_value=(
        "kernel-v7.3.6-r1", "a"*40,
        {"compatibility-amd64.log", "compatibility-arm64.log"}))
    def test_current_public_release_skips_both(self, previous, unchanged):
        self.assertEqual(planner.plan("7.3.6", "all", incremental=True), {"include":[]})
