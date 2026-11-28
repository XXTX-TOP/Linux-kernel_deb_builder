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
    return dict(moniker=moniker, version=version, iseol=eol, source=f"https://cdn.kernel.org/{name}")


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
    @patch("subprocess.check_output", return_value=b'[{"draft":true,"prerelease":false}]')
    def test_unpublished_release_is_rebuilt(self, _):
        self.assertFalse(planner.has_current_release("7.3.6"))
