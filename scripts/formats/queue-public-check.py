"""Dispatch native clients only after the signing run's newly published feed is live."""
import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen


def receipt_tag(artifacts):
    prefix = "public-clients-for-"
    tags = [a["name"][len(prefix):] for a in artifacts
            if not a["expired"] and a["name"].startswith(prefix)]
    if not tags:
        return None
    if len(tags) != 1 or not re.fullmatch(r"formats-v[0-9]+\.[0-9]+(?:\.[0-9]+)?-r[1-9][0-9]*", tags[0]):
        raise ValueError("Ambiguous or invalid formats publication receipt")
    return tags[0]


def api(path, *options):
    return json.loads(subprocess.check_output(["gh", "api", "-H", "X-GitHub-Api-Version: 2026-03-10", *options, path]))


def verify_feed(repo, tag):
    owner, name = repo.split("/")
    url = f"https://{owner.lower()}.github.io/{name}/repos/{tag}/xxtx-amd64.repo"
    for attempt in range(5):
        try:
            with urlopen(url, timeout=10) as response:
                lines = response.read(8192).decode().splitlines()
            expected = {f"baseurl={url.rsplit('/', 1)[0]}/rpm/amd64/", "repo_gpgcheck=1", "gpgcheck=1"}
            if expected <= set(lines):
                return
        except OSError:
            pass
        if attempt < 4:
            time.sleep(10)
    raise RuntimeError(f"Published client configuration is unavailable for {tag}")


def queue(repo, branch, producer):
    if not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9._-]+", repo) or not re.fullmatch("[1-9][0-9]*", producer):
        raise ValueError("Invalid repository or workflow run")
    pages = api(f"repos/{repo}/actions/runs/{producer}/artifacts?per_page=100", "--paginate", "--slurp")
    tag = receipt_tag(a for page in pages for a in page["artifacts"])
    if tag is None:
        print("This signing run published no new feed")
        return
    workflow = f"repos/{repo}/actions/workflows/formats-public.yml"
    query = urlencode({"branch": branch, "event": "workflow_dispatch", "per_page": 100})
    pages = api(f"{workflow}/runs?{query}", "--paginate", "--slurp")
    title = f"Verify public clients · {tag}"
    for page in pages:
        for run in page["workflow_runs"]:
            if run["display_title"] == title:
                print(f"Already scheduled: {run['html_url']}")
                return
    verify_feed(repo, tag)
    # Pages serializes these jobs. Acknowledging the created run before releasing
    # the queue also makes a deployment retry observe the previous dispatch.
    result = api(f"{workflow}/dispatches", "--method", "POST", "-f", f"ref={branch}",
                 "-f", f"inputs[tag]={tag}")
    if type(result.get("workflow_run_id")) is not int:
        raise RuntimeError("GitHub did not acknowledge the client workflow")
    print(f"Queued native checks: {result['html_url']}")


if __name__ == "__main__":
    queue(os.environ["GITHUB_REPOSITORY"], os.environ["DEFAULT_BRANCH"], sys.argv[1])
