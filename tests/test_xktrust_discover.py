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
