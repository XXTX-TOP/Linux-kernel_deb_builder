import os
from pathlib import Path
import subprocess
import tempfile
import unittest


WRAPPER = Path(__file__).resolve().parents[1] / "scripts/xolt/training-cc.sh"


class TrainingCompilerTests(unittest.TestCase):
    def test_source_validation_mounts_the_candidate_compiler_or_rejects_it(self):
        script = WRAPPER.parents[1] / "compat-test.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, body in {"dpkg": "echo arm64", "docker": 'echo "$@" >> "$LOG"; echo mock-image'}.items():
                stub = root / name
                stub.write_text("#!/bin/sh\n" + body + "\n")
                stub.chmod(0o755)
            prefix = root / "candidate"
            env = {**os.environ, "PATH": tmp + os.pathsep + os.environ["PATH"],
                   "LOG": str(root / "calls"), "XOLT_MODULE_LLVM": str(prefix)}
            self.assertNotEqual(subprocess.run(["bash", script, root], env=env).returncode, 0)
            (prefix / "bin").mkdir(parents=True)
            (prefix / "bin/clang").touch(mode=0o755)
            subprocess.run(["bash", script, root], env=env, check=True)
            calls = (root / "calls").read_text()
            self.assertEqual(calls.count("dst=/opt/xxtx-llvm,readonly"), 2)
            (root / "toolchain-provenance.json").touch()
            self.assertNotEqual(subprocess.run(["bash", script, root], env=env).returncode, 0)

    def test_profiles_only_selected_units_and_preserves_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("clang", "instrumented"):
                stub = root / name
                stub.write_text('#!/bin/sh\nprintf "%s\\n" "${0##*/}" "${LLVM_PROFILE_FILE:-}" "$@"\n')
                stub.chmod(0o755)
            env = {**os.environ, "PATH": tmp + os.pathsep + os.environ["PATH"],
                   "XOLT_PROFILE_DIR": tmp, "XOLT_INSTRUMENTED_CLANG": str(root / "instrumented")}
            env.pop("LLVM_PROFILE_FILE", None)
            for arg, expected, pattern in (
                ("--version", "clang", ""), ("-E", "clang", ""), ("/src/other/main.c", "clang", ""),
                ("/src/init/main.c", "instrumented", "main-%p.profraw"),
                ("/src/kernel/sched/core.c", "instrumented", "core-%p.profraw"),
                ("/src/mm/memory.c", "instrumented", "memory-%p.profraw"),
            ):
                with self.subTest(arg=arg):
                    result = subprocess.check_output([WRAPPER, "-Ipath with space", arg], env=env, text=True)
                    self.assertEqual(result.splitlines(), [expected, str(root / pattern) if pattern else "",
                                                           "-Ipath with space", arg])
