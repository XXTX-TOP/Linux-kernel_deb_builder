#!/usr/bin/env python3
"""Read the closed set of build inputs rendered by the GitHub Issue Form."""

import argparse
import json
import sys
from pathlib import Path
from typing import TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kernel_builder.upstream import KernelVersion  # noqa: E402

FIELDS = ("Channel", "Version", "LTS series", "Architecture", "Profile", "Compiler", "Cache")
OLD_FIELDS = ("Architecture", "Profile", "Channel")
CHOICES = {"channel": ("stable", "mainline", "longterm", "exact"),
           "architecture": ("all", "amd64", "arm64"), "profile": ("generic", "balanced", "minimal"),
           "compiler": ("gcc", "clang", "kernel-clang"), "cache": ("true", "false")}
APPROVAL = "/xkernel approve"


class Label(TypedDict):
    name: str


class OptionalIssueFields(TypedDict, total=False):
    labels: list[Label]
    pull_request: object


class Issue(OptionalIssueFields):
    state: str
    body: str
    number: int


class ApprovalDetails(TypedDict, total=False):
    comment: dict[str, str]
    label: Label


class ApprovalEvent(ApprovalDetails):
    issue: Issue
    action: str


def validate_choices(result: dict[str, str]) -> None:
    for key, choices in CHOICES.items():
        if result[key] not in choices:
            raise ValueError(f"Invalid {key} field.")
    version, series, channel = result["version"], result["lts_series"], result["channel"]
    if bool(version) != (channel == "exact") or (series and channel != "longterm"):
        raise ValueError("An exact build requires Version. Only longterm accepts LTS series.")
    if version:
        # Validate the signed tarball version locally; the build resolves its signature online.
        KernelVersion.parse(version).tarball_url()
    if series and KernelVersion.parse(series).series != series:
        raise ValueError("LTS series must use major.minor.")


def inputs(body: str) -> dict[str, str]:
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    # Keep open requests created with the previous three-field template usable.
    fields = OLD_FIELDS if lines[:1] == ["### Architecture"] else FIELDS
    result = dict(version="", lts_series="", compiler="gcc", cache="true")
    index = 0
    for name in fields:
        if lines[index:index + 1] != [f"### {name}"]:
            if name in {"Version", "LTS series"}:
                continue
            raise ValueError(f"Missing or out-of-order {name} field.")
        index += 1
        value = ""
        if index < len(lines) and not lines[index].startswith("### "):
            value = lines[index]
            index += 1
        key = name.lower().replace(" ", "_")
        result[key] = "" if value == "_No response_" else value
    if index != len(lines):
        raise ValueError("Unexpected text after the kernel build form.")
    validate_choices(result)
    return result


def approved(event: ApprovalEvent, current_issue: Issue, permission: str) -> dict[str, str]:
    issue = event["issue"]
    if ("pull_request" in issue or "pull_request" in current_issue
            or issue["state"] != "open" or current_issue["state"] != "open"):
        raise ValueError("An open issue is required.")
    command = event["action"] == "created" and event.get("comment", {}).get("body", "").strip() == APPROVAL
    label = (event["action"] == "labeled" and "label" in event and event["label"]["name"] == "build-approved"
             and any(item["name"] == "build-approved" for item in current_issue.get("labels", [])))
    if permission not in {"admin", "maintain", "write"} or not (command or label):
        raise ValueError("A current repository writer must approve by comment or build-approved label.")
    request = inputs(issue["body"])
    if request != inputs(current_issue["body"]) or issue["number"] != current_issue["number"]:
        raise ValueError("The requested build changed after approval.")
    return request


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("event", type=Path)
    p.add_argument("current_issue", type=Path)
    p.add_argument("permission", choices=["admin", "maintain", "write", "triage", "read", "none"])
    a = p.parse_args()
    values = approved(json.loads(a.event.read_text()), json.loads(a.current_issue.read_text()), a.permission)
    for key, value in values.items():
        print(f"{key}={value}")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError) as e:
        sys.exit(f"Invalid request: {e}")
