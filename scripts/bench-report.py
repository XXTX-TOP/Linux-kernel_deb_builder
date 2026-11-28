#!/usr/bin/env python3
"""Summarize complete paired QEMU observations, excluding the warm-up round."""
import csv
import statistics
import sys


def summarize(rows):
    measures = ("boot_ns", "getpid_ns", "pipe_ns")
    grouped = {variant: {} for variant in ("baseline", "candidate")}
    for row in rows:
        sample = int(row["sample"])
        variant = row["variant"]
        if sample in grouped[variant]:
            raise ValueError("duplicate variant/sample")
        grouped[variant][sample] = [int(row[key]) / 1e6 for key in measures]
    if any(set(samples) != set(range(6)) for samples in grouped.values()):
        raise ValueError("expected one warm-up and five measurements for each variant")

    print("| Guest measurement (ms) | Baseline median [min, max] | Candidate median [min, max] | Median change |")
    print("|---|---:|---:|---:|")
    for index, label in enumerate(("Boot to PID 1", "200,000 getpid syscalls", "5,000 pipe round trips")):
        cells = []
        medians = []
        for samples in grouped.values():
            values = [samples[n][index] for n in range(1, 6)]
            median = statistics.median(values)
            cells.append(f"{median:.2f} [{min(values):.2f}, {max(values):.2f}]")
            medians.append(median)
        change = (medians[1] / medians[0] - 1) * 100
        print(f"| {label} | {cells[0]} | {cells[1]} | {change:+.2f}% |")
    print("\nFive observations per kernel on one QEMU TCG runner. A positive change means a longer duration.")


if __name__ == "__main__":
    with open(sys.argv[1], newline="", encoding="utf-8") as stream:
        summarize(csv.DictReader(stream))
