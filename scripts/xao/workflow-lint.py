"""Validate GitHub-native scheduling keys and lint every underlying step with pinned actionlint."""
import argparse
import copy
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml


class Loader(yaml.SafeLoader):
    pass


Loader.yaml_implicit_resolvers = copy.deepcopy(Loader.yaml_implicit_resolvers)
for key, resolvers in Loader.yaml_implicit_resolvers.items():
    Loader.yaml_implicit_resolvers[key] = [rule for rule in resolvers if rule[0] != "tag:yaml.org,2002:bool"]
Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$", re.I), list("tTfF"))


def cache_mode(mapping):
    mode = mapping.pop("cache-mode", None)
    if mode is not None and mode not in ("none", "read", "write", "write-only"):
        raise ValueError(f"Unsupported cache-mode {mode!r}")


def normalize(workflow):
    cache_mode(workflow)
    for job in workflow.get("jobs", {}).values():
        cache_mode(job)
        if "steps" not in job:
            continue
        normalized, pending = [], set()
        for step in job["steps"]:
            if "parallel" in step:
                sub = step["parallel"]
                if set(step) - {"parallel", "name"} or not isinstance(sub, list) or not 1 <= len(sub) <= 10:
                    raise ValueError("Invalid parallel step group")
                if any(set(item) & {"parallel", "wait", "cancel", "wait-all", "background"} for item in sub):
                    raise ValueError("Parallel groups must contain plain run or uses steps")
                normalized.extend(sub)
                continue
            controls = set(step) & {"wait", "wait-all", "cancel"}
            if controls:
                key, = controls
                if set(step) - {key, "name"}:
                    raise ValueError(f"{key} only accepts name and its target")
                target = step[key]
                ids = [] if key == "wait-all" else target if isinstance(target, list) else [target]
                if (key == "wait-all" and target is not None) or (key == "cancel" and not isinstance(target, str)):
                    raise ValueError(f"Invalid {key} targets")
                if any(not isinstance(item, str) or item not in pending for item in ids):
                    raise ValueError(f"{key} refers to an unknown background step")
                if key == "wait-all":
                    pending.clear()
                else:
                    pending.difference_update(ids)
                continue
            if "background" in step:
                if step.pop("background") is not True or not step.get("id"):
                    raise ValueError("This repository gives each background step an explicit id")
                pending.add(step["id"])
            normalized.append(step)
        job["steps"] = normalized
    return workflow


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("actionlint")
    args = p.parse_args()
    repo = Path.cwd()
    # Preserve reusable workflow and local action paths for actionlint's semantic checks.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        dst = root / ".github/workflows"
        dst.mkdir(parents=True)
        (root / ".github/actions").symlink_to(repo / ".github/actions", target_is_directory=True)
        for file in (repo / ".github/workflows").glob("*.y*ml"):
            target = dst / file.name
            text = file.read_text()
            if not re.search(r"(?m)^\s*(?:- )?(?:background|wait|wait-all|cancel|parallel|cache-mode):", text):
                shutil.copyfile(file, target)
                continue
            try:
                target.write_text(yaml.safe_dump(normalize(yaml.load(text, Loader)), sort_keys=False, width=160))
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"{file.name}: {exc}") from exc
        subprocess.run([args.actionlint, "-ignore", '^unexpected key "queue" for "concurrency" section'], cwd=root, check=True)


if __name__ == "__main__":
    main()
