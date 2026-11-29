#!/usr/bin/env python3
"""Translate upstream KUnit JSON while preserving nested test names and missing evidence."""
import json
import os
import sys
from pathlib import Path


def cases(group, path):
    prefix = [*path, group["name"]]
    for child in group["test_cases"]:
        status = child["status"]
        if status not in {"PASS", "FAIL", "SKIP", "ERROR"}:
            raise ValueError(f"Unsupported KUnit status: {status}")
        yield {"name": "/".join([*prefix, child["name"]]), "status": status,
               "seconds": None, "detail": "Upstream KUnit result. See kunit.log for the test output."}
    for child in group["sub_groups"]:
        yield from cases(child, prefix)


def main():
    out = Path("lab-output")
    out.mkdir(exist_ok=True)
    try:
        parsed = json.loads((out / "kunit.json").read_text())
        tests = list(cases(parsed, []))
        for suite in ("list-kunit-test", "memcpy"):
            if not any(suite in t["name"].split("/")[:-1] and t["status"] == "PASS" for t in tests):
                tests.append({"name": suite, "status": "ERROR", "seconds": 0,
                              "detail": "No passing case in the required upstream suite"})
    except (OSError, KeyError, ValueError) as error:
        tests = [{"name": "kunit-results", "status": "ERROR", "seconds": 0, "detail": str(error)}]
    if sys.argv[1] != "success":
        tests.append({"name": "kunit-runner", "status": "ERROR", "seconds": 0, "detail": sys.argv[1]})
    report = {"schema_version": 1, "suite": "kernel-kunit", "arch": "amd64", "version": os.getenv("VERSION", ""),
              "profile": "uml-kunit", "compiler": os.getenv("KUNIT_CC", ""), "baseline": None, "environment": {
                  "target": "User-Mode Linux", "configuration": "LIST_KUNIT_TEST, MEMCPY_KUNIT_TEST",
                  "test_commit": os.getenv("GITHUB_SHA", ""), "source": os.getenv("SOURCE", ""),
                  "run": f"https://github.com/{os.getenv('GITHUB_REPOSITORY', '')}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"},
              "tests": tests}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(any(t["status"] in {"FAIL", "ERROR"} for t in tests))


if __name__ == "__main__":
    sys.exit(main())
