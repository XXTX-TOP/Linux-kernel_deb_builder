#!/usr/bin/env python3
"""Measure job-local compiler-cache outcomes and Kbuild object reuse."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def cache_record(stats_log):
    with stats_log.open() as stream:
        counts = Counter(line.strip() for line in stream if line.strip() and not line.startswith("#"))
    direct, preprocessed, misses = [counts[k] for k in ("direct_cache_hit", "preprocessed_cache_hit", "cache_miss")]
    hits = direct + preprocessed
    total = hits + misses
    return dict(direct_hits=direct, preprocessed_hits=preprocessed, misses=misses, cacheable_calls=total,
                hit_percent=round(100 * hits / total, 2) if total else None, counters=dict(sorted(counts.items())))


def object_state(output):
    objects = {}
    for directory, _, files in os.walk(output):
        for name in files:
            if name.endswith(".o"):
                path = Path(directory, name)
                stat = path.stat()
                objects[str(path.relative_to(output))] = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
    if not objects:
        raise ValueError("The baseline build contains no Kbuild objects")
    return objects


def repeat_build(output, report, command):
    before = object_state(output)
    sample = output / "init/main.o"
    initial_hash = hashlib.sha256(sample.read_bytes()).hexdigest()
    start = time.monotonic()
    subprocess.run(command, check=True)
    elapsed = round(time.monotonic() - start, 3)
    after = object_state(output)
    final_hash = hashlib.sha256(sample.read_bytes()).hexdigest()
    changed = sorted(name for name in before.keys() & after.keys() if before[name] != after[name])
    reused = len(before.keys() & after.keys()) - len(changed)
    result = dict(targets=["headers", "all"], elapsed_seconds=elapsed, objects_before=len(before), objects_after=len(after),
                  reused=reused, changed=len(changed), added=len(after.keys() - before.keys()),
                  removed=len(before.keys() - after.keys()), changed_examples=changed[:20],
                  sample="init/main.o", sample_sha256=final_hash,
                  sample_unchanged=(initial_hash == final_hash and before["init/main.o"] == after["init/main.o"]))
    report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)
    if reused != len(before) or reused != len(after) or not result["sample_unchanged"]:
        raise ValueError("Kbuild recompiled objects on the unchanged second pass; see incremental.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    cache = modes.add_parser("cache")
    cache.add_argument("log", type=Path)
    repeat = modes.add_parser("repeat")
    repeat.add_argument("output", type=Path)
    repeat.add_argument("report", type=Path)
    repeat.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode == "cache":
        print(json.dumps(cache_record(args.log), indent=2))
    else:
        repeat_build(args.output, args.report, args.command)
