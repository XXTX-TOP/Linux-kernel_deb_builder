import subprocess
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / 'scripts/configured-release.sh'


class KernelReleaseSync(unittest.TestCase):
    def test_arm64_defconfig_then_merged_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'auto').write_text('')
            (root / '.config').write_text('CONFIG_LOCALVERSION="-arm64-xxtxtop"\n')
            make = root / 'make'
            make.write_text("""#!/bin/sh
case "$2" in
  syncconfig) sed -n 's/CONFIG_LOCALVERSION="\\(.*\\)"/\\1/p' .config > auto ;;
  kernelrelease) printf '7.3.6%s\\n' "$(cat auto)" ;;
  *) exit 2 ;;
esac
""")
            make.chmod(0o755)
            result = subprocess.run(['bash', CHECK, root, 'arm64', make], cwd=root, check=True,
                                    capture_output=True, text=True)
            self.assertEqual(result.stdout.strip(), '7.3.6-arm64-xxtxtop')
            for config in ('CONFIG_LOCALVERSION=""', 'CONFIG_LOCALVERSION="-amd64-xxtxtop-desktop"'):
                (root / '.config').write_text(config+'\n')
                self.assertNotEqual(subprocess.run(['bash', CHECK, root, 'arm64', make], cwd=root,
                                    capture_output=True).returncode, 0)
