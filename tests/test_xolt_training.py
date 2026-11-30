import os
from pathlib import Path
import subprocess
import tempfile
import unittest


WRAPPER = Path(__file__).resolve().parents[1] / "scripts/xolt/training-cc.sh"


class TrainingCompilerTests(unittest.TestCase):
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
