import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/bench-run.sh"


class BenchmarkRunnerTests(unittest.TestCase):
    def test_native_qemu_omits_network_rom_and_surfaces_startup_errors(self):
        for arch, system in (("arm64", "aarch64"), ("amd64", "x86_64")):
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                sha = subprocess.check_output(["git", "-C", str(SCRIPT.parent), "rev-parse", "HEAD"], text=True).strip()
                for name, version in (("baseline", "6.12.119"), ("candidate", "6.12.120")):
                    dest = root / name
                    dest.mkdir()
                    (dest / "kernel").write_bytes(name.encode())
                    (dest / "input.json").write_text(json.dumps({
                        "version": version, "kernelrelease": version, "arch": arch, "profile": "minimal",
                        "compiler": "fixture-cc", "commit": sha, "tested_commit": sha,
                        "benchmark_input": {"ref": name, "url": "https://example.org/fixture"},
                    }))
                binaries = root / "bin"
                binaries.mkdir()
                stubs = {
                    "dpkg": 'echo "$GUEST_ARCH"',
                    "cc": 'if [ "$1" = "--version" ]; then echo cc; else touch root/init; fi',
                    "fakeroot": "printf initramfs",
                    "lscpu": "echo cpu",
                    "sha256sum": "echo digest",
                    "jq": "echo 6.12.119",
                    "timeout": 'shift 2; exec "$@"',
                    f"qemu-system-{system}": '''
if [ "$1" = "--version" ]; then echo QEMU; exit 0; fi
printf '%s\\n' "$@" > "$QEMU_ARG_LOG"
echo 'fixture: QEMU initialization failed' >&2
exit 43''',
                }
                for name, body in stubs.items():
                    exe = binaries / name
                    exe.write_text("#!/bin/sh\n" + body + "\n")
                    exe.chmod(0o755)
                trace = root / "qemu-args.txt"
                env = dict(os.environ, GUEST_ARCH=arch, QEMU_ARG_LOG=str(trace),
                           PATH=str(binaries) + os.pathsep + os.environ["PATH"])
                run = subprocess.run(["bash", str(SCRIPT), arch, str(root / "baseline"), str(root / "candidate"),
                                      str(root / "out")], env=env, capture_output=True, text=True)
                self.assertEqual(run.returncode, 43, run.stderr)
                self.assertIn("fixture: QEMU initialization failed", run.stderr)
                args = trace.read_text().splitlines()
                self.assertEqual(args.count("-nic"), 1)
                self.assertEqual(args[args.index("-nic") + 1], "none")
