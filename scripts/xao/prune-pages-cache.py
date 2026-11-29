"""Keep only small content-addressed public evidence ZIPs in the daily runner cache."""
import re
import sys
from pathlib import Path


def prune(directory, budget=32*1024*1024, max_file=2*1024*1024):
    kept = 0
    for path in sorted(directory.iterdir(), key=lambda p:p.lstat().st_mtime, reverse=True):
        if path.is_symlink() or not path.is_file() or not re.fullmatch('[a-f0-9]{64}', path.name):
            raise ValueError('Unexpected entry in Pages evidence cache')
        size = path.stat().st_size
        if 0 < size <= max_file and kept+size <= budget:
            kept += size
        else:
            path.unlink()
    return kept


if __name__ == '__main__':
    print('Retained bytes:',prune(Path(sys.argv[1])))
