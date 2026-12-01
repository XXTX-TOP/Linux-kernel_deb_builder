"""Model Context Protocol interface to the project's kernel releases, build requests and evidence."""
import argparse
from typing import Any, Literal
import subprocess
from urllib.error import URLError

from pathlib import Path
import json

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from evidence import build_diagnosis, build_request, config_review, lookup, patch_scope, release_summary, submit

server = MCPServer("XXTX Kernel Center")
Architecture = Literal["amd64", "arm64"]
Profile = Literal["generic", "balanced", "minimal"]
Channel = Literal["stable", "longterm", "mainline", "exact"]
BuildArch = Literal["all", "amd64", "arm64"]
Compiler = Literal["gcc", "clang", "kernel-clang"]


def checked(operation, *args):
    try:
        return operation(*args)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    except URLError as exc:
        raise ToolError("The Kernel Center evidence snapshot could not be retrieved.") from exc
    except subprocess.SubprocessError as exc:
        raise ToolError("The requested Git operation failed. Check the input and local GitHub status before retrying.") from exc


@server.tool()
def platform_projects(query: str = "") -> dict[str, Any]:
    """Find platform repositories and their public Actions records by name or purpose."""
    catalog = Path(__file__).resolve().parents[2] / "configs/platform/catalog.json"
    needle = query.strip().casefold()
    return {"items": [dict(row, actions="https://github.com/" + row["repo"] + "/actions")
                      for row in json.loads(catalog.read_text())
                      if needle in (row["repo"] + " " + row["summary"]).casefold()]}


@server.tool()
def kernel_evidence(collection: Literal["versions", "releases", "lab", "benchmarks", "security"],
                    version: str = "", architecture: Literal["", "amd64", "arm64"] = "",
                    query: str = "", limit: int = 12) -> dict[str, Any]:
    """Look up measured lab/benchmark rows, public release assets, upstream channels, or CISA advisory metadata.
    Preserve timestamps, sample counts and source URLs. Version also matches a full benchmark package revision.
    """
    return checked(lookup, collection, version, architecture, query, limit)


@server.tool()
def audit_kernel_config(config: str, architecture: Architecture, profile: Profile,
                        drivers: list[str]) -> dict[str, Any]:
    """Check a resolved .config and the driver names from a hardware report. Unknown drivers remain unclassified."""
    return checked(config_review, config, architecture, profile, drivers)


@server.tool()
def diagnose_build_log(log: str, step: str) -> dict[str, Any]:
    """Classify a build failure using the repository's Actions Doctor and extract relevant diagnostics."""
    return checked(build_diagnosis, log, step)


@server.tool()
def review_patch_scope(patch: str) -> dict[str, Any]:
    """List changed kernel paths and subsystems for review, including Kconfig and userspace ABI changes."""
    return checked(patch_scope, patch)


@server.tool()
def kernel_release_notes(tag: str, previous: str = "") -> dict[str, Any]:
    """Build a release-note fact sheet from verified release metadata and exact package checksums."""
    return checked(release_summary, tag, previous)


@server.tool()
def preview_build_request(channel: Channel = "stable", architecture: BuildArch = "all", profile: Profile = "generic",
                          compiler: Compiler = "gcc", version: str = "", lts_series: str = "", cache: bool = True) -> dict[str, Any]:
    """Validate a request and generate the prefilled GitHub Issue Form URL."""
    return checked(build_request, channel, architecture, profile, compiler, version, lts_series, cache)


def submit_build_request(channel: Channel, architecture: BuildArch, profile: Profile, compiler: Compiler,
                         version: str = "", lts_series: str = "", cache: bool = True) -> dict[str, Any]:
    """Create a public GitHub build-request issue using the local gh identity. Existing maintainer review applies."""
    request = checked(build_request, channel, architecture, profile, compiler, version, lts_series, cache)
    return checked(submit, request)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue-requests", action="store_true", help="Enable submitting build requests with the local gh login")
    if parser.parse_args().issue_requests:
        server.tool()(submit_build_request)
    server.run(transport="stdio")
