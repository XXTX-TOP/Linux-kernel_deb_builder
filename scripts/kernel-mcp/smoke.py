"""Exercise the real MCP stdio protocol, with optional anonymous public evidence checks."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import time

from mcp import Client, StdioServerParameters

DIRECTORY = Path(__file__).resolve().parent


async def check(public, server_coverage=None):
    arguments = [str(DIRECTORY/"server.py")]
    if server_coverage:
        arguments = ["-m", "coverage", "run", "--parallel-mode", "--data-file", str(server_coverage),
                     "--rcfile", str(DIRECTORY.parents[1]/".coveragerc"), *arguments]
    args = StdioServerParameters(command=sys.executable, args=arguments)
    async with Client(args, read_timeout_seconds=45) as client:
        listed = await client.list_tools()
        names = sorted(tool.name for tool in listed.tools)
        assert "submit_build_request" not in names
        cases = [
            ("platform_projects", {"query":"linux-lfs-builder"}),
            ("preview_build_request", {"architecture":"arm64", "channel":"longterm", "lts_series":"6.12"}),
            ("audit_kernel_config", {"config":"CONFIG_ARM64=y\nCONFIG_VIRTIO_NET=m\n", "architecture":"arm64",
                                     "profile":"minimal", "drivers":["virtio_net", "unknown-driver"]}),
            ("diagnose_build_log", {"log":"drivers/demo.c:12:4: error: invalid type", "step":"Compile"}),
            ("review_patch_scope", {"patch":"diff --git a/Kconfig b/Kconfig\n--- a/Kconfig\n+++ b/Kconfig\n@@ -1 +1 @@\n-A\n+B\n"}),
        ]
        if public:
            cases.append(("kernel_evidence", {"collection":"releases","architecture":"arm64","limit":1}))
        output = {"tools":names, "checks":[]}
        for name, params in cases:
            start = time.monotonic()
            answer = await client.call_tool(name, params)
            assert not answer.is_error, answer.content
            data = answer.structured_content
            if name == "platform_projects":
                assert data["items"][0]["actions"] == "https://github.com/LinuxKernelBuilder/linux-lfs-builder/actions"
            elif name == "preview_build_request":
                assert data["inputs"]["architecture"] == "arm64" and "lts_series=6.12" in data["url"]
            elif name == "audit_kernel_config":
                assert not data["boot_requirements_passed"] and data["hardware"][0]["driver"] == "unknown-driver"
                assert data["hardware"][1]["resolved"] == "m"
            elif name == "diagnose_build_log":
                assert data["diagnostics"][0]["line"] == 12
            elif name == "review_patch_scope":
                assert data["files"][0]["area"] == "configuration" and not data["compiled"]
            elif name == "kernel_evidence":
                row = data["items"][0]
                assert row["signature_verified"] and any(a["name"].endswith("_arm64.deb") for a in row["assets"])
                notes = await client.call_tool("kernel_release_notes", {"tag":row["tag"]})
                assert not notes.is_error and notes.structured_content["packages"]
                output["public_release"] = row["url"]
                output["snapshot_generated_at"] = data["generated_at"]
            output["checks"].append({"tool":name, "seconds":round(time.monotonic()-start, 3)})
        invalid = await client.call_tool("preview_build_request", {"version":"../../invalid"})
        assert invalid.is_error
        print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--public", action="store_true")
    p.add_argument("--server-coverage", type=Path, help="Collect subprocess-side coverage in this data file")
    options = p.parse_args()
    asyncio.run(check(options.public, options.server_coverage))
