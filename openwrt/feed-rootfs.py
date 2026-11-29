"""Fetch the native client rootfs using the target's authenticated upstream catalog."""
import sys
from pathlib import Path
from build import VERSIONS, asset, metadata

version, work = sys.argv[1], Path(sys.argv[2])
if version not in VERSIONS:
    raise SystemExit('Unsupported OpenWrt version')
catalog = work/'feed-catalog'
catalog.mkdir()
base, files, _ = metadata(version, 'x86/64', catalog)
asset(base, files, f'openwrt-{version}-x86-64-rootfs.tar.gz', work/'rootfs.tar.gz')
