#!/usr/bin/env python3
"""Copy a distribution-supplied native executable and its resolved ELF dependencies."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

root, source = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
dest = root / "tools" / sys.argv[3]
shutil.copy2(source, dest)
result = subprocess.run(["ldd", str(source)], text=True, capture_output=True)
if result.returncode and "not a dynamic executable" not in result.stderr + result.stdout:
    sys.exit(f"ldd failed for {source}: {result.stderr}")
for line in result.stdout.splitlines():
    if "=> not found" in line:
        sys.exit(f"Missing library for {source}: {line}")
    match = re.search(r"(?:^\s*|=>\s+)(/[^ ]+)\s+\(", line)
    if match:
        lib = Path(match[1])
        target = root / lib.relative_to("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(lib, target)
