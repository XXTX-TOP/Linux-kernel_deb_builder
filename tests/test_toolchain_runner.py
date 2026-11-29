import os
from pathlib import Path
import subprocess
import tempfile
import unittest

WRAPPER = Path(__file__).resolve().parents[1] / ".github/actions/setup-kernel/run-build.sh"


class ToolchainRunnerTests(unittest.TestCase):
    def test_native_default_invokes_the_unmodified_entry_point(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "build_action.sh").write_text('printf "%s\\n" "$@"\n')
            env = dict(os.environ, KERNEL_TOOLCHAIN_IMAGE="")
            proc = subprocess.run(["bash", str(WRAPPER), "7.3.6", "source"], cwd=directory,
                                  env=env, text=True, capture_output=True, check=True)
            self.assertEqual(proc.stdout.splitlines(), ["7.3.6", "source"])

    def test_container_forwards_only_build_inputs_and_preserves_verified_source_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docker = root / "docker"
            docker.write_text("""#!/bin/sh
printf '%s\\n' "$@" > args
for arg do
    case "$arg" in
        type=bind,src=*,dst=/run/kernel-job)
            host=${arg#type=bind,src=}
            host=${host%,dst=*}
            echo verified_source=true > "$host/output"
            echo 'compiled source signature verified' > "$host/summary"
            ;;
    esac
done
exit 7
""")
            docker.chmod(0o755)
            env = dict(os.environ, PATH=directory + os.pathsep + os.environ["PATH"],
                       KERNEL_TOOLCHAIN_IMAGE="ghcr.io/example/project-toolchain-gcc@sha256:" + "a" * 64,
                       GITHUB_OUTPUT=str(root / "output"), GITHUB_STEP_SUMMARY=str(root / "summary"),
                       GH_TOKEN="fixture-value", GITHUB_TOKEN="fixture-value")
            proc = subprocess.run(["bash", str(WRAPPER), "7.3.6", "source"], cwd=directory, env=env,
                                  text=True, capture_output=True)
            self.assertEqual(proc.returncode, 7)
            args = (root / "args").read_text().splitlines()
            for name in ("SOURCE_CACHE", "CCACHE_DIR", "CCACHE_MAXSIZE", "BUILD_JOBS", "DEB_COMPRESSION",
                         "KBUILD_INCREMENTAL_TEST", "GITHUB_RUN_NUMBER"):
                self.assertIn(name, args)
            for secret in ("GH_TOKEN", "GITHUB_TOKEN", "fixture-value"):
                self.assertNotIn(secret, args)
            self.assertEqual((root / "output").read_text(), "verified_source=true\n")
            self.assertIn("signature verified", (root / "summary").read_text())
