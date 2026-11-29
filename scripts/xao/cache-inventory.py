"""Inventory cache usage and optionally remove old caches of closed pull requests."""
import argparse
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from github_api import repo

OWNED_PREFIXES = ("kernel-source-v1-", "obj-v2-", "variant-v1-")
PR_MERGE = re.compile(r"refs/pull/([1-9][0-9]*)/merge")
ACTIVE = {"queued", "in_progress", "pending", "requested", "waiting"}


def pages(path, field):
    page = 1
    while True:
        result = repo(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")[field]
        yield from result
        if len(result) < 100:
            break
        page += 1


def candidate(entry, now, stale_days):
    if not entry["key"].startswith(OWNED_PREFIXES):
        return None
    match = PR_MERGE.fullmatch(entry["ref"])
    accessed = datetime.fromisoformat(entry["last_accessed_at"].replace("Z", "+00:00"))
    if match and accessed < now - timedelta(days=stale_days):
        return int(match[1])
    return None


def inactive_closed_pr(number):
    pull = repo(f"/pulls/{number}")
    if pull["state"] != "closed":
        return False
    sha = pull["head"]["sha"]
    return not any(run["status"] in ACTIVE for run in pages(f"/actions/runs?head_sha={sha}", "workflow_runs"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", default=7, type=int, choices=range(3, 31))
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    entries = list(pages("/actions/caches", "actions_caches"))
    checked, removable, removed = {}, [], []
    for entry in entries:
        pr = candidate(entry, now, args.days)
        if pr and pr not in checked:
            checked[pr] = inactive_closed_pr(pr)
        if pr and checked[pr]:
            removable.append(entry["id"])
            if args.apply:
                query = urlencode({"key": entry["key"], "ref": entry["ref"]})
                fresh = next((row for row in pages(f"/actions/caches?{query}", "actions_caches")
                              if row["id"] == entry["id"]), None)
                if fresh and candidate(fresh, datetime.now(timezone.utc), args.days) == pr and inactive_closed_pr(pr):
                    repo(f"/actions/caches/{entry['id']}", method="DELETE")
                    removed.append(entry["id"])
    by_ref = {}
    for entry in entries:
        stat = by_ref.setdefault(entry["ref"], {"count": 0, "bytes": 0})
        stat["count"] += 1
        stat["bytes"] += entry["size_in_bytes"]
    total = sum(row["bytes"] for row in by_ref.values())
    report = dict(as_of=now.isoformat(), count=len(entries), bytes=total, by_ref=by_ref,
                  days=args.days, dry_run=not args.apply, candidates=removable, deleted=removed,
                  caches=[{k: e[k] for k in ("id", "ref", "key", "size_in_bytes", "created_at", "last_accessed_at")}
                          for e in entries])
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as output:
            print(f"### Actions cache usage\n\n{len(entries)} entries, {total/1024**3:.2f} GiB. "
                  f"{len(removable)} eligible closed-PR entries, {len(removed)} removed.", file=output)


if __name__ == "__main__":
    main()
