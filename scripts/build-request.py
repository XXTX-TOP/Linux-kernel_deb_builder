#!/usr/bin/env python3
"""Read the closed set of build inputs rendered by the GitHub Issue Form."""

import argparse
import json
import sys
from pathlib import Path
from typing import TypedDict

FIELDS = {
    "Architecture": ("all", "amd64", "arm64"),
    "Profile": ("generic", "minimal"),
    "Channel": ("stable", "longterm", "mainline"),
}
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


def inputs(body: str) -> dict[str, str]:
    # Match the complete ordered form. Reject duplicate sections, free text and Markdown.
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if len(lines) != 2 * len(FIELDS):
        raise ValueError("Expected exactly the three Issue Form fields.")
    result = {}
    for (label, allowed), heading, value in zip(FIELDS.items(), lines[::2], lines[1::2]):
        if heading != f"### {label}" or value not in allowed:
            raise ValueError(f"Invalid {label} field.")
        result[label.lower()] = value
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
