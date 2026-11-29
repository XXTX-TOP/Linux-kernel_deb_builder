"""Publish compact search data from checksum- and signature-verified device records."""
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build import CATALOG, VERSIONS, metadata


def read_target(pair):
    version, target = pair
    with tempfile.TemporaryDirectory() as directory:
        base, _, data = metadata(version, target, Path(directory))
    devices = []
    for key, profile in data["profiles"].items():
        titles = [" ".join(filter(None, (t.get("vendor"), t.get("model"), t.get("variant"), t.get("title"))))
                  for t in profile.get("titles", [])]
        sizes = [image["size"] for image in profile["images"] if isinstance(image.get("size"), int) and image["type"] in ("sysupgrade", "combined", "combined-efi")]
        devices.append(dict(id=key, label=" / ".join(titles) or key, stock_bytes=min(sizes, default=None)))
    return version, target, dict(url=base, kernel=data["linux_kernel"], devices=devices)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    index = {v: {} for v in VERSIONS}
    with ThreadPoolExecutor(max_workers=4) as pool:
        pairs = [(v, t) for v in VERSIONS for t in CATALOG["targets"]]
        for version, target, row in pool.map(read_target, pairs):
            index[version][target] = row
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dict(versions=index, editions=CATALOG["editions"],
        features=CATALOG["features"]), ensure_ascii=False, separators=(',', ':')) + '\n')
