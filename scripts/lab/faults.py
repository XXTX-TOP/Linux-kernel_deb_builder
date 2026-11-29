"""Run isolated failure fixtures and publish measured outcomes with each command's log."""
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKS = {
    "source-timeout-and-damaged-archive": "test_lab_faults.FaultTests.test_source_timeout_uses_mirror_and_corrupt_archive_prevents_extract",
    "untrusted-signature": "test_upstream.UpstreamPolicyTests.test_downloader_does_not_extract_a_wrongly_signed_tarball",
    "insufficient-space": "test_lab_faults.FaultTests.test_low_disk_rejects_build_before_source_download",
    "missing-or-modified-package": "test_recovery.RecoveryTests.test_only_complete_checked_bundles_pass",
    "qemu-failure-log": "test_boot.BootTests.test_qemu_error_is_visible_and_preserves_status",
    "github-throttle": "test_lab_faults.FaultTests.test_api_backoff_before_a_second_get",
    "draft-upload-retry": "test_lab_faults.FaultTests.test_failed_draft_upload_can_resume",
    "failed-grub-selection": "test_xkernel.RecoveryTests.test_grub_normal_entry_exact_and_unique",
    "repeated-approval": "test_build_request.RequestTests.test_roles_pr_closed_and_edits",
    "invalid-issue-input": "test_build_request.RequestTests.test_ambiguous_or_free_form_values_rejected",
}


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=True, parents=True)
    report = dict(schema_version=1, suite="fault-injection", arch=platform.machine(), profile="fixture",
                  environment={"platform": platform.platform(), "scope": "local fixtures, ephemeral test key"},
                  tests=[])
    cases = [(name, [sys.executable, "-m", "unittest", "-v", test]) for name, test in CHECKS.items()]
    cases.append(("apt-index-and-package-integrity", ["bash", str(ROOT/"scripts/lab/fault-apt.sh")]))
    for name, command in cases:
        start = time.monotonic()
        log = out/(name + ".log")
        if name.startswith("apt-") and not shutil.which("apt-ftparchive"):
            status, detail = "SKIP", "apt-ftparchive unavailable"
        else:
            try:
                with log.open("w") as f:
                    result = subprocess.run(command, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=180,
                                            env={**os.environ, "PYTHONPATH": str(ROOT/"tests")})
                status = "PASS" if result.returncode == 0 else "FAIL"
                detail = f"{log.name}, exit {result.returncode}"
            except (OSError, subprocess.TimeoutExpired) as exc:
                status, detail = "ERROR", str(exc)
        row = dict(name=name, status=status, seconds=round(time.monotonic()-start, 3), detail=detail)
        report["tests"].append(row)
        print(status, name, detail, flush=True)
    (out/"report.json").write_text(json.dumps(report, indent=2)+"\n")
    return int(any(r["status"] in {"FAIL", "ERROR"} for r in report["tests"]))


if __name__ == "__main__":
    sys.exit(main())
