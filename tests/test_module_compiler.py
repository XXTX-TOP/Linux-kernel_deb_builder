"""Select a distro GCC that can honor the exact options used by the installed headers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class ModuleCompilerTests(unittest.TestCase):
    def test_native_stack_init_and_minimum_alignment_compiler_selection(self):
        script = Path(__file__).resolve().parents[1]/'scripts/compat-container.sh'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            gcc = root/'gcc'
            gcc.write_text('#!/bin/sh\nfor arg do [ "$arg" != "$UNSUPPORTED" ] || exit 1; done\nexit 0\n')
            gcc.chmod(0o755)
            config = root/'config'
            aligned = 'CONFIG_CC_HAS_MIN_FUNCTION_ALIGNMENT=y\nCONFIG_FUNCTION_ALIGNMENT=16\n'
            hardened = 'CONFIG_INIT_STACK_ALL_ZERO=y\n'
            for text, unsupported, expected in [(aligned+hardened, '-fmin-function-alignment=16', 'gcc-14'),
                                                (hardened, '-ftrivial-auto-var-init=zero', 'gcc-12'),
                                                (aligned+hardened, 'none', 'gcc'),
                                                (aligned.replace('=16','=0'), '-fmin-function-alignment=0', 'gcc')]:
                with self.subTest(expected=expected, config=text):
                    config.write_text(text)
                    env = dict(os.environ, PATH=temp+':'+os.environ['PATH'], UNSUPPORTED=unsupported)
                    result = subprocess.check_output(['bash', script, '--module-compiler', config], env=env, text=True)
                    self.assertEqual(result.strip(), expected)
