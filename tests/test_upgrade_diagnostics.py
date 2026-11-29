import json
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch

DIAG = runpy.run_path(str(Path(__file__).resolve().parents[1]/'openwrt/upgrade_diagnostics.py'))


class UpgradeDiagnostics(unittest.TestCase):
    def test_diagnostic_extracts_only_the_bounded_boot_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mbr = bytearray(512)
            mbr[440:444] = bytes.fromhex('01020304')
            mbr[450] = 0x83
            struct.pack_into('<II', mbr, 454, 1, 1)
            mbr[510:] = b'\x55\xaa'
            disk = root/'disk'
            disk.write_bytes(bytes(mbr) + b'B'*512 + b'secret root data')
            with patch('subprocess.check_output', side_effect=[b'grub config',b'kernel']):
                record = DIAG['bios_boot_files'](disk,root)
            self.assertEqual(record['mbr_partuuid'],'04030201-02')
            self.assertEqual((root/'boot.ext4').read_bytes(),b'B'*512)
            self.assertNotIn('secret',json.dumps(record))
            mbr[450] = 0xee
            disk.write_bytes(mbr)
            with self.assertRaises(ValueError):
                DIAG['bios_boot_files'](disk,root)
