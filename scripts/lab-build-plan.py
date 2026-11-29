#!/usr/bin/env python3
"""Plan native build experiments and summarize repeated within-runner comparisons."""
import argparse
import json
import statistics
from itertools import product


STAGES = ("demo", "jobs", "cache", "cache-size", "cache-compression", "cross-version", "packaging", "source",
          "incremental", "full-matrix", "confirm", "cache-integrity")


def plan(stage, architecture, profile, compiler, workload, repetitions=2):
    def choose(value, choices):
        if value == "all":
            return choices
        if value not in choices:
            raise ValueError(f"Invalid matrix input: {value}")
        return [value]
    if stage not in STAGES or workload not in ("sample", "full") or repetitions not in (2, 3, 5):
        raise ValueError("Invalid experiment")
    cache_cells = ["off", "on"] if stage == "full-matrix" else ["controlled"]
    if stage == "confirm":
        profile = "generic"
        cache_cells = [f"pair-{n}" for n in range(1, repetitions + 1)]
    cells = product(choose(architecture, ["amd64", "arm64"]), choose(profile, ["minimal", "generic"]),
                    choose(compiler, ["gcc", "clang"]), cache_cells)
    return {"include": [dict(arch=a, profile=p, compiler=c, cache=k) for a, p, c, k in cells]}


def dimensions(stage, cache):
    if stage == "packaging":
        return {"package-format": ["xz", "zstd", "gzip"],
                **{f"package-level-{alg}": ["1", "3", "6", "9"] for alg in ("xz", "zstd", "gzip")},
                **{f"package-threads-{alg}": ["1", "2", "4"] for alg in ("xz", "zstd")}}
    options = {"demo": ["2", "4"], "jobs": ["2", "4", "5", "6", "8"],
               "cache": ["disabled", "cold", "warm"], "cache-size": ["512M", "1G", "2G", "3G"],
               "cache-compression": ["-1", "1", "3", "6"], "cross-version": ["cold", "prior-version"],
               "source": ["cold", "cached"], "incremental": ["clean", "reuse"], "full-matrix": [cache],
               "confirm": ["production", "candidate"], "cache-integrity": ["private-corruption"]}
    dim = "jobs" if stage == "demo" else stage
    return {dim: options[stage]}


def recommendations(rows):
    output = []
    for dim in sorted({r["dimension"] for r in rows}):
        group = [r for r in rows if r["dimension"] == dim and r["status"] == "PASS"]
        variants = sorted({r["setting"] for r in group})
        times = {v: {r["repeat"]: r["elapsed_seconds"] for r in group if r["setting"] == v} for v in variants}
        if len(variants) < 2 or any(len(s) < 2 or set(s) != set(times[variants[0]]) for s in times.values()):
            continue
        ranking = sorted(variants, key=lambda v: statistics.median(times[v].values()))
        first, second = ranking[:2]
        median = statistics.median(times[first].values())
        runner_up = statistics.median(times[second].values())
        decisive = all(times[first][n] < times[second][n] for n in times[first]) and runner_up > 0 and median <= runner_up * .95
        if dim == "cache-size" and max((r.get("cache_bytes") or 0 for r in group), default=0) < 512_000_000:
            decisive = False
        result = dict(dimension=dim, setting=first if decisive else None, fastest_observed=first,
                      median_seconds=median, next_median_seconds=runner_up, repeats=len(times[first]),
                      status="PASS" if decisive else "SKIP", scope="same runner and workload only")
        if dim.startswith("package-"):
            sizes = {v: statistics.median(r["package_bytes"] for r in group if r["setting"] == v) for v in variants}
            result.update(fastest_median_bytes=sizes[first], smallest_observed=min(sizes, key=sizes.get), median_bytes=sizes)
        output.append(result)
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("stage", "architecture", "profile", "compiler", "workload"):
        p.add_argument(n)
    p.add_argument("repetitions", type=int, default=2, nargs="?")
    a = p.parse_args()
    print(json.dumps(plan(a.stage, a.architecture, a.profile, a.compiler, a.workload, a.repetitions)))
