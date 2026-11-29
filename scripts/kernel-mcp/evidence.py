"""Local reviews and source-qualified public evidence for the Kernel MCP tools."""
import json
import re
import runpy
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

SCRIPTS = Path(__file__).resolve().parents[1]
PROJECT = "XXTX-TOP/Linux-kernel_deb_builder"
GITHUB = "https://github.com/" + PROJECT
CENTER = "https://xxtx-top.github.io/Linux-kernel_deb_builder/api/v1/"
COLLECTIONS = {"releases", "versions", "lab", "benchmarks", "security"}
REQUEST = runpy.run_path(str(SCRIPTS / "build-request.py"))
AUDIT = runpy.run_path(str(SCRIPTS / "audit-kconfig.py"))["audit"]
DIAGNOSE = runpy.run_path(str(SCRIPTS / "xao/doctor.py"))["diagnose"]
DRIVERS = {
    "nvme": "BLK_DEV_NVME", "ahci": "SATA_AHCI", "virtio_blk": "VIRTIO_BLK",
    "virtio_net": "VIRTIO_NET", "virtio-pci": "VIRTIO_PCI", "virtio_scsi": "SCSI_VIRTIO",
    "e1000e": "E1000E", "igb": "IGB", "r8169": "R8169", "iwlwifi": "IWLWIFI",
    "amdgpu": "DRM_AMDGPU", "i915": "DRM_I915", "nouveau": "DRM_NOUVEAU",
    "xhci_hcd": "USB_XHCI_HCD", "xhci-pci": "USB_XHCI_PCI",
}


def snapshot(collection):
    if collection not in COLLECTIONS:
        raise ValueError("Unknown Kernel Center collection")
    url = CENTER + collection + ".json"
    with urlopen(url, timeout=25) as response:
        if response.geturl() != url:
            raise ValueError("Kernel Center redirected the evidence request")
        data = response.read(12 * 1024**2 + 1)
    if len(data) > 12 * 1024**2:
        raise ValueError("Evidence snapshot exceeds size limit")
    record = json.loads(data)
    if not isinstance(record["items"], list):
        raise ValueError("Invalid Kernel Center collection")
    return record


def lookup(collection, version="", architecture="", query="", limit=12):
    if not 1 <= limit <= 40 or len(version) > 64 or len(query) > 80:
        raise ValueError("Use a limit of 1–40 and a short search term")
    if collection == "security" and version:
        raise ValueError("The advisory feed does not establish whether an individual kernel version is affected")
    record = snapshot(collection)
    rows = []
    for row in record["items"]:
        if version and version not in {row.get(k) for k in ("version", "tag", "baseline", "candidate")}:
            continue
        if architecture and collection in ("lab", "benchmarks") and row.get("arch") != architecture:
            continue
        if query and not any(query.casefold() in str(row.get(k, "")).casefold() for k in
                             ("id", "title", "name", "suite", "status", "channel", "tag")):
            continue
        if collection == "releases":
            row = dict(row, assets=[a for a in row["assets"] if not architecture or a["arch"] in (architecture, "all", None)])
        rows.append(row)
        if len(rows) >= limit:
            break
    return {"generated_at": record["generated_at"], "source": record["source"], "items": rows}


def release_summary(tag, previous=""):
    record = snapshot("releases")
    by_tag = {row["tag"]: row for row in record["items"] if row["signature_verified"]}
    if tag not in by_tag or (previous and previous not in by_tag):
        raise ValueError("Expected release tags verified in the current public snapshot")
    current = by_tag[tag]
    if previous and by_tag[previous]["published_at"] >= current["published_at"]:
        raise ValueError("The comparison release must precede this one")
    def packages(row):
        return {a["name"]:a["digest"] for a in row["assets"] if a["name"].endswith(".deb")}
    files = packages(current)
    original = packages(by_tag[previous]) if previous else {}
    return {"tag": tag, "version": current["version"], "published_at": current["published_at"],
            "source": current["url"], "generated_at": record["generated_at"],
            "comparison": by_tag[previous]["url"] if previous else None,
            "packages": files, "added_or_changed": [n for n in files if original.get(n) != files[n]],
            "removed": sorted(original.keys() - files.keys())}


def patch_scope(text):
    if not 0 < len(text) <= 262144:
        raise ValueError("Supply a unified patch of at most 256 KiB")
    # --numstat parses the patch without applying it or invoking hooks.
    with tempfile.TemporaryDirectory() as directory:
        result = subprocess.run(["git", "apply", "--numstat", "-z", "--"], cwd=directory, input=text.encode(),
                                capture_output=True, timeout=10, check=True)
    paths = []
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        counts = record.decode().split("\t", 2)
        if len(counts) != 3:
            raise ValueError("Unsupported patch filename")
        added, deleted, name = counts
        if not re.fullmatch(r"[\w.+/-]+", name) or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unexpected path in patch")
        area = "userspace ABI" if name.startswith("include/uapi/") else (
            "configuration" if Path(name).name.startswith("Kconfig") else Path(name).parts[0])
        paths.append(dict(path=name, area=area, added=added, deleted=deleted))
    if not 1 <= len(paths) <= 256:
        raise ValueError("Expected one to 256 changed paths")
    return {"files": paths, "applied": False, "compiled": False, "verification": GITHUB+"/actions/workflows/dev-patch-ci.yml"}


def config_review(text, arch, profile, drivers):
    if len(text) > 1_200_000 or len(drivers) > 128 or any(not re.fullmatch(r"[\w.-]{1,80}", d) for d in drivers):
        raise ValueError("Configuration or driver list exceeds input bounds")
    if not re.search(r"^CONFIG_[A-Z0-9_]+=", text, re.M):
        raise ValueError("Supply a resolved Linux .config")
    problem = ""
    with tempfile.TemporaryDirectory() as tmp:
        config, output = Path(tmp)/"config", Path(tmp)/"features.tsv"
        config.write_text(text)
        try:
            AUDIT(config, arch, profile, output)
        except ValueError as exc:
            problem = str(exc)
        features = [dict(zip(("symbol", "resolved", "requirement"), line.split("\t")))
                    for line in output.read_text().splitlines()[1:]]
    settings = dict(re.findall(r"^CONFIG_([A-Z0-9_]+)=(y|m|n)$", text, re.M))
    settings.update(dict.fromkeys(re.findall(r"^# CONFIG_([A-Z0-9_]+) is not set$", text, re.M), "n"))
    hardware = []
    for driver in sorted(set(drivers)):
        symbol = DRIVERS.get(driver)
        hardware.append({"driver": driver, "symbol": "CONFIG_"+symbol if symbol else None,
                         "resolved": settings.get(symbol, "absent") if symbol else "unknown"})
    return {"arch": arch, "profile": profile, "boot_requirements_passed": not problem, "problem": problem,
            "features": features, "hardware": hardware}


def build_diagnosis(log, step):
    if len(log) > 100_000 or not 1 <= len(step) <= 160:
        raise ValueError("Supply up to 100,000 log characters and one failing step name")
    job = dict(name=step, id=0, conclusion="failure", steps=[dict(name=step, conclusion="failure")])
    report = DIAGNOSE(job, [line[:2048] for line in log.splitlines()])
    return {key: report[key] for key in ("category", "advice", "diagnostics")}


def build_request(channel, arch, profile, compiler, version, lts_series, cache):
    params = dict(channel=channel, version=version, lts_series=lts_series, arch=arch,
                  profile=profile, compiler=compiler, cache=str(cache).lower())
    if any(len(v) > 80 or "\n" in v or "\r" in v for v in params.values()):
        raise ValueError("Invalid form field")
    values = dict(params, architecture=arch)
    body = "\n\n".join("### " + field + "\n\n" + (values[field.lower().replace(" ", "_")] or "_No response_")
                       for field in REQUEST["FIELDS"])
    validated = REQUEST["inputs"](body)
    title = f"[Kernel build] {version or lts_series or channel} · {arch} · {profile}"
    url = GITHUB+"/issues/new?"+urlencode(dict(template="kernel-build.yml", title=title, **params))
    return dict(url=url, body=body, title=title, inputs=validated)


def submit(request):
    result = subprocess.run(["gh", "issue", "create", "--repo", PROJECT, "--title", request["title"], "--body-file", "-"],
                            input=request["body"], capture_output=True, text=True, timeout=45, check=True)
    url = result.stdout.strip()
    if not re.fullmatch(re.escape(GITHUB)+r"/issues/[1-9][0-9]*", url):
        raise ValueError("Check the issue tracker for the request before submitting again")
    return {"issue": url, "status": "submitted for maintainer review"}
