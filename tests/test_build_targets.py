import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    target = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(target)
    return target


versions = load("target_versions", "get-newest-version.py")
configs = load("target_configs", "scripts/audit-kconfig.py")


def row(version, eol=False, moniker="longterm"):
    return {"version": version, "moniker": moniker, "iseol": eol,
            "source": f"https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-{version}.tar.xz"}


class BuildTargets(unittest.TestCase):
    @patch.object(versions, "urlopen")
    def test_archived_version(self, opener):
        version, url = versions.exact_release("6.12.0")
        self.assertEqual((version, url), ("6.12", "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.tar.xz"))
        request = opener.call_args.args[0]
        self.assertEqual(request.full_url, url[:-2] + "sign")
        self.assertEqual(request.method, "HEAD")

    @patch.object(versions, "urlopen", side_effect=HTTPError("x", 404, "absent", {}, None))
    def test_missing_release(self, _):
        with self.assertRaisesRegex(ValueError, "No signed"):
            versions.exact_release("6.12.999")

    @patch.object(versions, "urlopen")
    def test_reject_invalid_pins_before_network(self, opener):
        for value in ("6.12-rc1", "6.12/a", "6.12.01", "-1", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                versions.exact_release(value)
        opener.assert_not_called()

    def test_lts_series(self):
        feed = {"releases": [row("6.12.100"), row("6.1.80"), row("6.1.100", True), row("6.1.9")]}
        self.assertEqual(versions.resolve(feed, "longterm", "6.1")[0], "6.1.80")
        with self.assertRaisesRegex(ValueError, "No current"):
            versions.resolve(feed, "longterm", "5.15")
        for invalid in ("6", "6.12.30", "6.*"):
            with self.assertRaises(ValueError):
                versions.resolve(feed, "longterm", invalid)

    def test_stable_rejects_rc(self):
        rc = row("7.4-rc1", moniker="mainline")
        with self.assertRaisesRegex(ValueError, "Unexpected kernel version"):
            versions.resolve({"releases": [rc], "latest_stable": rc}, "stable")

    def test_features_and_minimal_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            config, report = (Path(temp) / n for n in ("config", "report"))
            config.write_text("".join(f"CONFIG_{key}=y\n" for key in (*configs.BOOT, *configs.ARCH_BOOT['amd64']))
                              + "CONFIG_WIREGUARD=m\n# CONFIG_ZRAM is not set\n")
            configs.audit(config, "amd64", "generic", report)
            self.assertIn("CONFIG_WIREGUARD\tm\treport", report.read_text())
            self.assertIn("CONFIG_ZRAM\tn\treport", report.read_text())
            with self.assertRaisesRegex(ValueError, "VIRTIO_BLK=absent"):
                configs.audit(config, "amd64", "minimal", report)
            with self.assertRaisesRegex(ValueError, "ARM64=absent"):
                configs.audit(config, "arm64", "generic", report)

    def test_conflicting_inputs(self):
        cmd = [sys.executable, str(ROOT / "get-newest-version.py")]
        for args in (["stable", "--version", "6.12"], ["exact"], ["mainline", "--lts-series", "6.1"]):
            self.assertEqual(subprocess.run(cmd + args, capture_output=True).returncode, 2)
