"""Normalize measured results for the public lab without executing report contents."""
import json
import math

STATUS = {"PASS", "FAIL", "SKIP", "ERROR"}
WORKFLOWS = {"deployment-trials.yml", "proxmox-host.yml", "distro-installed.yml", "network-services.yml", "toolchain-retest.yml", "resource-benchmark.yml", "cache-prewarm.yml", "xolt-pair.yml", "xolt-compare.yml", "xolt-source.yml", "xolt-environment.yml", "ecosystems.yml", "immortalwrt.yml", "formats-public.yml", "boot-images.yml", "openwrt-build.yml", "build-benchmark.yml", "kernel-selftest.yml", "kernel-kunit.yml", "kernel-reproducibility.yml",
             "kernel-stress.yml", "kernel-security.yml", "fault-injection.yml", "distribution-packages.yml", "vendor-kernel.yml", "cross-kernel.yml", "formats.yml", "distro-vm.yml", "grub-trial.yml", "reproducibility.yml", "toolchains.yml"}


def duration(value):
    return value if type(value) in (float, int) and math.isfinite(value) and value >= 0 else None


def short(value, limit=500):
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value if value is not None else "")[:limit]


RESOURCE_FIELDS = ("seconds", "cpu_pct", "memory_gib", "free_disk_gib", "disk_read_mib_s",
                   "disk_write_mib_s", "net_rx_mib_s", "net_tx_mib_s", "cpu_psi_pct",
                   "memory_psi_pct", "io_psi_pct")


def resource_series(value, peak=None):
    """Accept only bounded elapsed-time series from the native sampler for public charts."""
    if not isinstance(value, dict) or value.get("fields") != list(RESOURCE_FIELDS):
        return None
    rows = value.get("samples")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 120:
        return None
    previous = -1
    for row in rows:
        if not isinstance(row, list) or len(row) != len(RESOURCE_FIELDS):
            return None
        if any(cell is not None and duration(cell) is None for cell in row):
            return None
        if row[0] is None or row[0] < previous:
            return None
        previous = row[0]
    result = {"fields": list(RESOURCE_FIELDS), "samples": rows}
    if isinstance(peak, dict) and all(k in peak and (peak[k] is None or duration(peak[k]) is not None)
                                      for k in RESOURCE_FIELDS[1:]):
        result["peak"] = {k: peak[k] for k in RESOURCE_FIELDS[1:]}
    return result


def report_rows(files, run, artifact):
    # Failed jobs can upload raw diagnostics without a completed report.
    if "report.json" not in files:
        return []
    report = json.loads(files["report.json"])
    if not isinstance(report, dict) or report.get("schema_version") != 1 or not isinstance(report.get("suite"), str):
        raise ValueError("Unknown testing lab report schema")
    records = report.get("tests", report.get("experiments"))
    if not isinstance(records, list) or len(records) > 2000:
        raise ValueError("Invalid testing lab record list")
    common = dict(suite=short(report["suite"]), arch=short(report.get("arch")), version=short(report.get("version")),
                  profile=short(report.get("profile")), compiler=short(report.get("compiler")),
                  baseline=short(report.get("baseline", report.get("baseline_version"))),
                  environment=short(report.get("environment"), 1200), run_id=run["id"], url=run["url"],
                  artifact_url=artifact["url"], sha=run["sha"], started_at=run["started_at"])
    series = resource_series(report.get("resource_series"), report.get("peak")) if report["suite"] == "resources" else None
    rows = []
    for item in records:
        if not isinstance(item, dict) or item.get("status") not in STATUS:
            raise ValueError("Unrecognized lab test status")
        title = item.get("name") or " ".join(short(item.get(k)) for k in ("dimension", "setting")).strip()
        if not title:
            raise ValueError("Missing lab test name")
        rows.append(dict(common, name=short(title), status=item["status"],
                         seconds=duration(item.get("seconds", item.get("elapsed_seconds"))),
                         detail=short(item.get("detail") or item.get("evidence") or item.get("reason")),
                         repeat=short(item.get("repeat")), regression=item.get("regression") is True))
        if series is not None and title == "resource-sampling":
            rows[-1]["resource_series"] = series
    return rows


def historical_rows(compatibility, benchmarks):
    """Use only completed, observed checks. Same distribution proof can be exported twice."""
    seen = set()
    rows = []
    for item in compatibility:
        key = (item["url"], item["arch"], item["distribution"], item["profile"], item["version"])
        if key in seen or item["status"] != "passed":
            continue
        seen.add(key)
        rows.append(dict(suite="compatibility", name=item["distribution"], arch=item["arch"], profile=item["profile"],
                         version=item["version"], url=item["url"], status="PASS", environment=item["distribution"]))
    for item in benchmarks:
        for metric in item["metrics"]:
            rows.append(dict(suite="qemu-benchmark", name=metric["name"], arch=item["arch"], baseline=item["baseline"],
                             version=item["candidate"], url=item["url"], run_id=item["run_id"], status="PASS",
                             environment="QEMU TCG", regression=metric.get("regression"), detail=f'{metric["baseline_ms"]} → {metric["candidate_ms"]} ms'
                             f' ({metric["change_pct"]:+.2f}%)'))
    return rows
