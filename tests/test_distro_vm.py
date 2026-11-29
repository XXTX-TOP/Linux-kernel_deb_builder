import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
report = runpy.run_path(str(ROOT / "scripts/lab/distro-vm-report.py"))["tests"]
LOG = "\n".join(("XXTX_UEFI_LIVE 7.3.6-test", "XXTX_LIVE deepin 25.3 7.3.6-test overlay",
                 "XXTX_GREETER wayland", "XXTX_LIVE_END 7.3.6-test"))


class LiveMediaTests(unittest.TestCase):
    def test_guest_identity_and_session_are_separate_evidence(self):
        rows = report(LOG, "deepin", "25", "7.3.6-test", True)
        self.assertEqual([row["status"] for row in rows], ["PASS"] + ["SKIP"] * 4)
        rows = report(LOG + "\nXXTX_DESKTOP wayland user", "deepin", "25", "7.3.6-test", True)
        self.assertEqual(rows[1]["status"], "PASS")
        for log, family, major, release in ((LOG, "openkylin", "25", None), (LOG, "deepin", "2", None),
                (LOG, "deepin", "25", "other"), (LOG.replace("XXTX_LIVE_END", ""), "deepin", "25", None),
                (LOG.replace("XXTX_UEFI_LIVE 7.3.6-test", "XXTX_UEFI_LIVE other"), "deepin", "25", None),
                (LOG + "\n" + LOG, "deepin", "25", None)):
            with self.subTest(family=family, major=major, release=release):
                self.assertEqual(report(log, family, major, release, True)[0]["status"], "ERROR")

    def test_pinned_publisher_images(self):
        records = [line.split("\t") for line in (ROOT / "scripts/lab/distro-media.tsv").read_text().splitlines()]
        self.assertEqual({row[0] for row in records}, {"deepin-23", "deepin-25", "openkylin-2", "openkylin-3"})
        for _, _, family, _, algorithm, digest, url, source, kernel, initrd in records:
            host = "deepin.com" if family == "deepin" else "openkylin.top"
            self.assertTrue(url.startswith(f"https://cdimage.{host}/") and url.endswith(".iso"))
            self.assertTrue(source.startswith("https://"))
            self.assertRegex(digest, "^[a-f0-9]{%d}$" % (64 if algorithm == "sha256" else 32))
            self.assertTrue(kernel.startswith("/") and initrd.startswith("/"))
