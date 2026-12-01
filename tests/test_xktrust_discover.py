import sys
import unittest
from pathlib import Path
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts/trust"), *sys.path]):
    import discover


def release(tag, name, day):
    return {
        "draft": False,
        "tag_name": tag,
        "published_at": f"2026-11-{day:02}T00:00:00Z",
        "assets": [{"name": name}],
    }


class Discovery(unittest.TestCase):
    def test_picks_newest_real_channel_without_collapsing_arches_or_feed_formats(self):
        items = [
            release("kernel-v7.3.5-r2", "linux.deb", 25),
            release("kernel-v7.3.6-r3", "linux.deb", 26),
            release("openwrt-v25.12.5-r2", "openwrt-25.12.5-x86-64-ext4-combined-efi.img.gz", 25),
            release("openwrt-v25.12.6-r3", "openwrt-25.12.6-x86-64-ext4-combined-efi.img.gz", 26),
            release("openwrt-v25.12.6-r4", "openwrt-25.12.6-armsr-armv8-ext4-combined-efi.img.gz", 26),
            release("openwrt-feed-v25.12.6-r5", "a-1.apk", 26),
            release("openwrt-feed-v24.10.8-r6", "a_1.ipk", 26),
        ]
        selected = {r["tag_name"] for r in discover.select(items)}
        self.assertEqual(
            selected, {r["tag_name"] for r in items if r["published_at"].startswith("2026-11-26")}
        )

    def test_manifests_need_both_verified_predicates_from_the_release_workflow(self):
        import base64
        import hashlib
        import json
        import tempfile

        package = b"catalog"
        checksum = "sha256:" + hashlib.sha256(package).hexdigest()
        row = release("alpine-v7.3.7-r3", "SHA256SUMS", 26)
        row["assets"][0]["digest"] = checksum
        items = []
        for typ in discover.PREDICATES:
            encoded = base64.b64encode(json.dumps({"predicateType": typ}).encode()).decode()
            items.append({"bundle": {"dsseEnvelope": {"payload": encoded}}})
        def fetch(url, dest):
            self.assertEqual(url, "https://github.com/o/r/releases/download/alpine-v7.3.7-r3/SHA256SUMS")
            dest.write_bytes(package)
        with tempfile.TemporaryDirectory() as tmp, patch.object(discover, "api") as api, \
                patch.object(discover, "release_file", side_effect=fetch), patch.object(discover.subprocess, "run") as verify:
            api.return_value = {"attestations": items[:1]}
            self.assertTrue(discover.missing("o/r", row, Path(tmp)))
            verify.assert_not_called()
            api.return_value = {"attestations": items}
            self.assertFalse(discover.missing("o/r", row, Path(tmp)))
            self.assertEqual(2, verify.call_count)
            for cmd in verify.call_args_list:
                self.assertIn("--deny-self-hosted-runners", cmd.args[0])
                self.assertIn("o/r/.github/workflows/xktrust.yml", cmd.args[0])
                self.assertTrue(cmd.kwargs["check"])
            row["assets"][0]["digest"] = "sha256:" + "b"*64
            with self.assertRaisesRegex(ValueError, "Changed public"):
                discover.missing("o/r", row, Path(tmp))
            row["assets"][0]["digest"] = "unknown"
            with self.assertRaisesRegex(ValueError, "Invalid public"):
                discover.missing("o/r", row, Path(tmp))

    def test_discovery_ignores_active_jobs_and_does_not_mask_authorization_errors(self):
        import json
        import subprocess
        rows = [release(tag, "SHA256SUMS", 26) for tag in ("kernel-v7.3.7-r3", "alpine-v7.3.7-r3")]
        calls = [rows, {"workflow_runs": [{"status": "in_progress", "display_title": "XKTRUST · " + rows[0]["tag_name"]}]}]
        with patch.object(discover.subprocess, "run") as command, patch.object(discover, "missing", return_value=True):
            command.side_effect = [subprocess.CompletedProcess([], 0, json.dumps(value), "") for value in calls]
            self.assertEqual(["alpine-v7.3.7-r3"], discover.plan("o/r", Path(".")))
            command.side_effect = None
            command.return_value = subprocess.CompletedProcess([], 1, "", "(HTTP 404)")
            self.assertEqual({"attestations": []}, discover.api("missing", missing_ok=True))
            command.return_value = subprocess.CompletedProcess([], 1, "", "(HTTP 403)")
            with self.assertRaises(subprocess.CalledProcessError):
                discover.api("private", missing_ok=True)
