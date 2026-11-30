#!/usr/bin/env python3
"""Report only matched compiler runs from complete, counterbalanced, booted build pairs."""
import json
import os
import statistics
import sys
from pathlib import Path


def read_cells(path):
    # Older runs wrote a stream of pretty-printed objects; new runs write one object per line.
    decoder = json.JSONDecoder()
    text = path.read_text().strip()
    rows = []
    while text:
        value, end = decoder.raw_decode(text)
        if not isinstance(value, dict) or len(rows) >= 6:
            raise ValueError("expected at most six measurement objects")
        rows.append(value)
        text = text[end:].lstrip()
    return rows


def report(rows, runs):
    if len(runs) != 2 or len(set(runs)) != 2 or len(rows) not in (2, 4, 6):
        raise ValueError("expected two distinct candidates and 1–3 complete pairs")
    digests = {r["detail"]["config_sha256"] for r in rows}
    if len(digests) != 1:
        raise ValueError("effective kernel configuration differs; cannot compare build times")
    for idx, row in enumerate(rows):
        pair, pos = divmod(idx, 2)
        expected = runs[pos if pair % 2 == 0 else 1 - pos]
        detail = row["detail"]
        if ((detail["source_run"], detail["pair"], detail["position"]) != (expected, pair+1, pos+1) or
                row["status"] != "PASS" or detail.get("booted") is not True or row["seconds"] <= 0):
            raise ValueError("incomplete or incorrectly ordered source comparison")
    output = []
    for run in runs:
        cells = [r for r in rows if r["detail"]["source_run"] == run]
        med = statistics.median(r["seconds"] for r in cells)
        output.append(dict(name=cells[0]["name"], status="PASS", seconds=med, detail=dict(
            source_run=run, image=cells[0]["detail"]["image"], config_sha256=next(iter(digests)),
            repetitions=len(cells), compile_seconds=[r["seconds"] for r in cells],
            package_seconds=[r["detail"]["package_seconds"] for r in cells])))
    return dict(tests=output, measurements=rows, baseline=runs[0], candidate=runs[1],
                median_change_percent=round(100 * (output[1]["seconds"] / output[0]["seconds"] - 1), 3))


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    rows = read_cells(dest / "cells.jsonl")
    output = report(rows, [int(os.environ[k]) for k in ("FIRST", "SECOND")])
    output.update(schema_version=1, suite="XOLT source comparison", status="PASS", arch=os.environ["ARCH"],
                  version=os.environ["VERSION"], profile=os.environ["PROFILE"], compiler=os.environ["COMPONENT"],
                  environment="Same native runner, jobs=4, cold compiler cache, fixed build path; CPU in cpu.json")
    (dest / "report.json").write_text(json.dumps(output, indent=2) + "\n")
