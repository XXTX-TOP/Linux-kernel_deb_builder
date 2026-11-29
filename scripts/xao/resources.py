"""Collect native runner CPU, memory, network, disk and PSI evidence with no extra dependencies."""
import argparse
import csv
import json
import os
import shutil
import signal
import time
from pathlib import Path

FIELDS = ("seconds", "cpu_pct", "memory_gib", "free_disk_gib", "disk_read_mib_s", "disk_write_mib_s",
          "net_rx_mib_s", "net_tx_mib_s", "cpu_psi_pct", "memory_psi_pct", "io_psi_pct")
MIB = 1024 ** 2


def pressure(kind):
    path = Path("/proc/pressure") / kind
    if not path.exists():
        return None
    fields = path.read_text().splitlines()[0].split()
    return int(next(value[6:] for value in fields if value.startswith("total=")))


def snapshot():
    cpu = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    mem = {line.split()[0]: int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()}
    disk = [row.split() for row in Path("/proc/diskstats").read_text().splitlines()]
    devices = {entry.name for entry in Path("/sys/block").iterdir()
               if (entry / "device").exists() and not entry.name.startswith(("loop", "ram", "sr"))}
    disk = [row for row in disk if row[2] in devices]
    network = [row.split(":", 1)[1].split() for row in Path("/proc/net/dev").read_text().splitlines()[2:]
               if row.split(":", 1)[0].strip() != "lo"]
    return {"clock": time.monotonic(), "total": sum(cpu), "idle": cpu[3] + cpu[4],
            "memory": (mem["MemTotal:"] - mem["MemAvailable:"]) / 1024 ** 2,
            "disk_free": shutil.disk_usage(".").free / 1024 ** 3,
            "disk_read": sum(int(row[5]) * 512 for row in disk), "disk_write": sum(int(row[9]) * 512 for row in disk),
            "rx": sum(int(row[0]) for row in network), "tx": sum(int(row[8]) for row in network),
            **{kind + "_psi": pressure(kind) for kind in ("cpu", "memory", "io")}}


def sample(before, after, start):
    elapsed = max(after["clock"] - before["clock"], 0.000001)
    ticks = after["total"] - before["total"]
    cpu = 100 * (1 - (after["idle"] - before["idle"]) / ticks) if ticks else 0
    values = [after["clock"] - start, cpu, after["memory"], after["disk_free"]]
    values += [max(0, after[key] - before[key]) / MIB / elapsed for key in ("disk_read", "disk_write", "rx", "tx")]
    for key in ("cpu_psi", "memory_psi", "io_psi"):
        values.append(None if after[key] is None or before[key] is None else max(0, after[key] - before[key]) / (elapsed * 10000))
    return [round(val, 4) if val is not None else "" for val in values]


def chart(rows, dest):
    groups = [("CPU busy (%)", ("cpu_pct",)), ("Memory used and disk free (GiB)", ("memory_gib", "free_disk_gib")),
              ("Disk throughput (MiB/s)", ("disk_read_mib_s", "disk_write_mib_s")),
              ("Network throughput (MiB/s)", ("net_rx_mib_s", "net_tx_mib_s")),
              ("Linux PSI, some stall (%)", ("cpu_psi_pct", "memory_psi_pct", "io_psi_pct"))]
    colors = ("#154a85", "#b44a12", "#168063")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="580" viewBox="0 0 900 580" role="img"><title>Native runner resources over elapsed seconds</title>',
           '<rect width="900" height="580" fill="white"/><g font-family="sans-serif" fill="#172c41" font-size="13">']
    duration = max(float(rows[-1]["seconds"]), 0.001)
    for index, (title, keys) in enumerate(groups):
        y = 110 * index + 25
        series = [[(float(row["seconds"]), float(row[key])) for row in rows if row[key] != ""] for key in keys]
        largest = max([value for line in series for _, value in line] + [0.1])
        svg += [f'<text x="14" y="{y}">{title}</text><text x="14" y="{y+24}">{largest:.1f}</text>',
                f'<path d="M72 {y+4}v68h799" fill="none" stroke="#acb6c1"/>']
        for i, (key, line) in enumerate(zip(keys, series)):
            points = " ".join(f"{72 + t/duration*799:.1f},{y + 72 - v/largest*66:.1f}" for t, v in line)
            svg += [f'<polyline fill="none" stroke="{colors[i]}" stroke-width="1.3" points="{points}"/>',
                    f'<text fill="{colors[i]}" x="{360+i*155}" y="{y}">{key}</text>']
            if len(line) == 1:
                x, y_point = points.split(",")
                svg.append(f'<circle cx="{x}" cy="{y_point}" r="2.5" fill="{colors[i]}"/>')
    svg += [f'<text x="72" y="573">0 s</text><text x="810" y="573">{duration:.0f} s</text></g></svg>']
    dest.write_text("\n".join(svg) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--interval", type=float, default=5)
    p.add_argument("--limit", type=float, default=6*60*60)
    args = p.parse_args()
    if not 0.1 <= args.interval <= 120 or not args.interval <= args.limit <= 6*60*60:
        p.error("Sampling interval or duration is out of range")
    args.directory.mkdir(parents=True, exist_ok=True)
    before = snapshot()
    start = before["clock"]
    stopped = False

    def stop(*_):
        nonlocal stopped
        stopped = True

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    filename = args.directory / "resources.csv"
    with filename.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        while True:
            time.sleep(args.interval)
            after = snapshot()
            writer.writerow(sample(before, after, start))
            stream.flush()
            before = after
            if stopped or (args.directory / "stop").exists() or after["clock"] - start >= args.limit:
                break
    with filename.open() as stream:
        rows = list(csv.DictReader(stream))
    chart(rows, args.directory / "resources.svg")
    seconds = float(rows[-1]["seconds"])
    report = dict(schema_version=1, suite="resources", arch=os.environ.get("EXPECTED_ARCH", "amd64"),
                  version=os.environ.get("VERSION", "workflow"), profile=os.environ.get("PROFILE", "ci"),
                  compiler=os.environ.get("COMPILER", "runner"), baseline=None, environment={"runner_image": os.environ.get("ImageVersion", "local")},
                  tests=[dict(name="resource-sampling", status="PASS", seconds=seconds,
                              detail=f"{len(rows)} samples, {args.interval}s interval; resources.svg and resources.csv")],
                  sample_count=len(rows), peak={key:max((float(r[key]) for r in rows if r[key] != ""), default=None) for key in FIELDS[1:]})
    count = min(len(rows), 120)
    indexes = [i * (len(rows) - 1) // max(1, count - 1) for i in range(count)]
    report["resource_series"] = {"fields": list(FIELDS), "samples": [
        [float(rows[i][k]) if rows[i][k] != "" else None for k in FIELDS] for i in indexes]}
    (args.directory / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
