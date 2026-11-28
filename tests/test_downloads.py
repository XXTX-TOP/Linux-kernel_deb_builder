import importlib.util
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("downloads", ROOT / "scripts/render-downloads.py")
downloads = importlib.util.module_from_spec(spec)
spec.loader.exec_module(downloads)

REPO = "example/kernel"
URL = "https://github.com/" + REPO


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.append(dict(attrs)["href"])


def release(version, arch="amd64", date="2026-10-01T12:00:00Z"):
    tag = f"kernel-v{version}-r2"
    base = f"{URL}/releases/download/{tag}/"
    files = [f"linux-image-{version}-test_{version}-2_{arch}.deb", f"linux-headers-{version}-test_{version}-2_{arch}.deb",
             "SHA256SUMS", "SHA256SUMS.sig", "InRelease", "Packages.gz", "xxtx-linux-kernel.gpg"]
    return {"tag_name": tag, "draft": False, "prerelease": False, "published_at": date,
            "assets": [{"name": name, "state": "uploaded", "size": 1024, "browser_download_url": base + name}
                       for name in files]}


class DownloadCenterTests(unittest.TestCase):
    def test_empty_has_no_placeholder_downloads(self):
        html = downloads.render(REPO, [])
        self.assertIn("暂无正式发布", html)
        self.assertFalse(any("/download/" in url for url in Links(html).urls))

    def test_uses_api_asset_links_and_architecture(self):
        row = release("6.12.20", arch="arm64")
        html = downloads.render(REPO, [row])
        self.assertIn("<h3>arm64</h3>", html)
        self.assertNotIn("<h3>amd64</h3>", html)
        self.assertIn(row["assets"][0]["browser_download_url"], Links(html).urls)
        self.assertIn(URL + "#安装正式版", Links(html).urls)

    def test_invalid_archives_and_incomplete_assets_are_filtered(self):
        row = release("6.12.20")
        row["assets"][1]["browser_download_url"] = "javascript:alert(1)"
        row["assets"][2]["state"] = "new"
        row["assets"][4]["size"] = 0
        html = downloads.render(REPO, [row, dict(release("9.9.9"), draft=True),
                                        dict(release("8.8.8"), prerelease=True)])
        self.assertNotIn("9.9.9", html)
        self.assertNotIn("8.8.8", html)
        self.assertNotIn("javascript:", html)
        self.assertNotIn("配套头文件", html)
        self.assertNotIn("APT 安装说明", html)
        self.assertNotIn(row["assets"][2]["browser_download_url"], Links(html).urls)

    def test_marked_latest_and_escaping(self):
        old = release("6.12.15")
        new = release("6.12.20", date="2026-11-01T12:00:00Z")
        html = downloads.render(REPO, [old, new], old["tag_name"])
        self.assertIn("<h2>Linux 6.12.15</h2>", html)
        self.assertIn("<summary>Linux 6.12.20", html)
        old["published_at"] = "<script>unsafe"
        self.assertNotIn("<script>", downloads.render(REPO, [old]))
        with self.assertRaises(ValueError):
            downloads.render('x/"><script>', [])
