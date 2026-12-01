"""Check every maintained Python source against the project's published quality targets."""
import argparse
import json
import os
import subprocess
from pathlib import Path


def tracked_python():
    paths = []
    names = subprocess.check_output(["git", "ls-files", "-z"])
    for raw in filter(None, names.split(b"\0")):
        path = Path(os.fsdecode(raw))
        if path.is_relative_to("tests") or path.is_relative_to("legacy/history"):
            continue
        if path.suffix == ".py":
            paths.append(str(path))
        elif path.suffix == "" and path.is_file():
            with path.open("rb") as stream:
                first_line = stream.readline(180)
            if first_line.startswith(b"#!") and b"python" in first_line:
                paths.append(str(path))
    return sorted(paths)


def coverage_counts(report, paths):
    summaries = [report["files"][name]["summary"] for name in paths]
    return (sum(row["covered_lines"] for row in summaries),
            sum(row["num_statements"] for row in summaries))


def summarize(report, paths, findings):
    lines = ["| Python statement coverage | Covered / total | Measured | Required |",
             "| --- | ---: | ---: | ---: |"]
    passed = not findings
    for name, selected, target in (
        ("Core (src/kernel_builder)", [s for s in paths if s.startswith("src/kernel_builder/")], 90),
        ("All maintained Python", paths, 80),
    ):
        covered, statements = coverage_counts(report, selected)
        if statements == 0:
            raise ValueError(f"Empty coverage scope: {name}")
        lines.append(f"| {name} | {covered} / {statements} | {100 * covered / statements:.2f}% | {target}% |")
        passed = passed and covered * 100 >= target * statements
    lines.extend(["", f"Functions with McCabe complexity above 10: {len(findings)}"])
    return "\n".join(lines), passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    paths = tracked_python()
    args.output.mkdir(parents=True, exist_ok=True)
    measured = args.output / "coverage.json"
    subprocess.run(["coverage", "json", "-o", str(measured), *paths], check=True)
    lint = subprocess.run(["ruff", "check", "--isolated", "--no-cache", "--ignore-noqa",
                           "--select", "C901", "--output-format=json", *paths],
                          text=True, stdout=subprocess.PIPE)
    if lint.returncode not in (0, 1):
        lint.check_returncode()
    findings = json.loads(lint.stdout)
    for item in findings:
        item["filename"] = str(Path(item["filename"]).relative_to(Path.cwd()))
    (args.output / "complexity.json").write_text(json.dumps(findings, indent=2) + "\n")
    summary, passed = summarize(json.loads(measured.read_text()), paths, findings)
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            print(summary, file=output)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
