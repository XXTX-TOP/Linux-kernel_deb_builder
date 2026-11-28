#!/usr/bin/env python3
"""Render a static download center from paginated GitHub Releases API responses."""

import argparse
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

ARCHES = ("amd64", "arm64")
TAG = re.compile(r"kernel-v([0-9]+\.[0-9]+(?:\.[0-9]+)?)-r([1-9][0-9]*)")
STYLES = """
:root { color-scheme:light; --ink:#15262c; --muted:#52656b; --line:#cad5d2; --green:#075b49; }
* { box-sizing:border-box; }
body { margin:0; background:#f5f7f4; color:var(--ink); font:16px/1.65 "Inter","PingFang SC","Microsoft YaHei",sans-serif; }
main,nav,footer { width:min(1090px,calc(100% - 48px)); margin:auto; }
nav { display:flex; justify-content:space-between; gap:18px; align-items:center; padding:20px 0; border-bottom:1px solid var(--line); }
nav div { display:flex; flex-wrap:wrap; gap:4px 16px; }
nav strong { font-size:1.05rem; letter-spacing:.02em; }
a { color:var(--green); text-underline-offset:4px; }
a:focus-visible,summary:focus-visible { outline:3px solid #b97903; outline-offset:4px; }
header { padding:clamp(42px,7vw,85px) 0 28px; }
h1,h2,h3,p { margin:0; }
h1 { font-size:clamp(2.1rem,6vw,4.2rem); letter-spacing:-.05em; line-height:1.15; }
header p,.meta,footer { color:var(--muted); }
header p { margin-top:14px; }
section { margin:26px 0 44px; }
h2 { font-size:clamp(1.4rem,3vw,2rem); line-height:1.25; }
h3 { font-size:1.35rem; }
.meta { margin:7px 0 16px; }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr)); gap:16px; }
article { background:white; border:1px solid var(--line); border-radius:8px; padding:22px; }
ul { list-style:none; padding:0; margin:10px 0 0; }
li { display:flex; justify-content:space-between; gap:10px; border-top:1px solid var(--line); padding:7px 0; }
small { color:var(--muted); white-space:nowrap; font-variant-numeric:tabular-nums; }
.links { display:flex; flex-wrap:wrap; gap:8px 18px; margin:16px 0 0; }
details { border-bottom:1px solid var(--line); padding:16px 0; }
summary { cursor:pointer; font-weight:600; }
footer { padding:18px 0 32px; border-top:1px solid var(--line); font-size:.9rem; }
code { font-family:"IBM Plex Mono",monospace; font-size:.94em; }
"""


def link(label, url):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def repository_url(repository):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*", repository):
        raise ValueError("Expected GitHub owner/repository")
    return f"https://github.com/{repository}"


def published(releases, repo_url):
    result = []
    for row in releases:
        tag = row["tag_name"]
        match = TAG.fullmatch(tag)
        if not match or row["draft"] or row["prerelease"] or not row.get("published_at"):
            continue
        base = f"{repo_url}/releases/download/{tag}/"
        assets = {}
        for item in row["assets"]:
            name = item["name"]
            if item["state"] != "uploaded" or item["size"] <= 0 or "/" in name:
                continue
            if item["browser_download_url"] != base + quote(name, safe=""):
                continue
            assets[name] = (item["browser_download_url"], item["size"])
        if not any(name.startswith("linux-image-") and name.endswith(f"_{arch}.deb")
                   for name in assets for arch in ARCHES):
            continue
        result.append((tag, match[1], match[2], row["published_at"], assets))
    return sorted(result, key=lambda item: item[3], reverse=True)


def asset_row(label, asset):
    url, size = asset
    unit = f"{size / 1048576:.1f} MiB" if size >= 1048576 else f"{max(1, (size + 1023) // 1024)} KiB"
    return f'<li>{link(label, url)}<small>{unit}</small></li>'


def release_links(release, repo):
    tag, _, _, _, assets = release
    cards = []
    for arch in ARCHES:
        rows = []
        for prefix, label in (("linux-image-", "内核镜像"), ("linux-headers-", "配套头文件")):
            for name, asset in sorted(assets.items()):
                if name.startswith(prefix) and name.endswith(f"_{arch}.deb"):
                    rows.append(asset_row(label, asset))
        if not rows:
            continue
        for name, label in ((f"kernel-{arch}.config", "内核配置"), (f"boot-{arch}.log", "启动日志"),
                            (f"build-info-{arch}.json", "构建信息")):
            if name in assets:
                rows.append(asset_row(label, assets[name]))
        cards.append(f"<article><h3>{arch}</h3><ul>{''.join(rows)}</ul></article>")
    controls = [link(label, assets[name][0]) for name, label in
                (("SHA256SUMS", "SHA-256 清单"), ("SHA256SUMS.sig", "清单签名"), ("xxtx-linux-kernel.gpg", "发布公钥"))
                if name in assets]
    if {"InRelease", "Packages.gz", "xxtx-linux-kernel.gpg"} <= assets.keys():
        controls.append(link("APT 安装说明", repo + "#安装正式版"))
    controls.append(link("GitHub 发布记录", f"{repo}/releases/tag/{tag}"))
    return '<div class="grid">' + "".join(cards) + '</div><p class="links">' + "".join(controls) + "</p>"


def render(repository, records, latest_tag=None):
    repo = repository_url(repository)
    releases = published(records, repo)
    if releases:
        # GitHub allows maintainers to mark an older release as latest.
        latest = next((entry for entry in releases if entry[0] == latest_tag), releases[0])
        _, version, revision, stamp, _ = latest
        content = (f"<section><h2>Linux {escape(version)}</h2>"
                   f'<p class="meta">修订 r{escape(revision)} · 发布于 {escape(stamp[:10])}</p>'
                   + release_links(latest, repo) + "</section>")
        history = []
        for item in releases:
            if item[0] == latest[0]:
                continue
            history.append(f"<details><summary>Linux {escape(item[1])} · r{escape(item[2])} · "
                           f"{escape(item[3][:10])}</summary>{release_links(item, repo)}</details>")
        if history:
            content += "<section><h2>历史版本</h2>" + "".join(history) + "</section>"
    else:
        content = ("<section><h2>暂无正式发布的软件包</h2><p>构建、双架构测试及签名通过后，"
                   "可在此下载内核镜像和配套头文件。</p><p class=\"links\">"
                   + link("查看构建进度", repo + "/actions/workflows/build.yml") + "</p></section>")
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light"><title>内核下载 · XXTX Linux Kernel</title>
<style>{STYLES}</style></head><body><nav aria-label="项目导航"><strong>XXTX Linux Kernel</strong>
<div>{link("申请定制构建", repo + "/issues/new?template=kernel-build.yml")}{link("源代码 ↗", repo)}</div></nav><main><header><h1>Linux 内核下载</h1>
<p>在目标系统运行 <code>dpkg --print-architecture</code>，选择匹配架构的 Debian 软件包。</p>
</header>{content}</main><footer>{link("全部 Releases", repo + "/releases")}</footer></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--releases", required=True, type=Path, help="gh api --paginate --slurp result")
    parser.add_argument("--latest-tag")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    pages = json.loads(args.releases.read_text())
    records = [row for page in pages for row in page]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(args.repository, records, args.latest_tag), encoding="utf-8")


if __name__ == "__main__":
    main()
