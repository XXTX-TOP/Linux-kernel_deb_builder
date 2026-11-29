import importlib.util
import socket
import subprocess
import time
import tempfile
import threading
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("wrt_console", Path(__file__).resolve().parents[1] / "openwrt/network-console.py")
console = importlib.util.module_from_spec(spec)
spec.loader.exec_module(console)


class LocalSerialProtocol(unittest.TestCase):
    def test_echo_is_not_evidence_and_exit_status_survives(self):
        with tempfile.TemporaryDirectory() as temp, socket.socket(socket.AF_UNIX) as server:
            path = Path(temp) / 'tty'
            server.bind(str(path))
            server.listen(1)

            def guest():
                conn, _ = server.accept()
                with conn:
                    self.assertEqual(conn.recv(1), b'\r')
                    wire = b''
                    while b'__LAB_END_' not in wire or not wire.endswith(b'\r'):
                        wire += conn.recv(1024)
                    self.assertLess(max(map(len, wire.split(b'\r'))), 255)
                    self.assertRegex(wire, rb'__LAB_BEGIN_([a-f0-9]+)__')
                    result = subprocess.run(['sh'], input=wire.replace(b'\r', b'\n'), capture_output=True, check=True)
                    self.assertTrue(result.stdout.endswith(b':77\n'))
                    conn.sendall(wire + b'\r\n' + result.stdout[:-2])
                    time.sleep(0.1)
                    conn.sendall(result.stdout[-2:])

            worker = threading.Thread(target=guest)
            worker.start()
            command = ": '" + ("chunked; $quoted " * 65) + "'; printf '\\033[1;94mfeature unavailable\\033[0m'; exit 77"
            self.assertEqual(console.run(path, command, 3), (77, 'feature unavailable'))
            worker.join()


    def test_reboot_ignores_first_session_and_bootloader(self):
        import runpy
        import sys
        from unittest.mock import patch

        root = Path(__file__).resolve().parents[1] / 'openwrt'
        with patch.object(sys, 'path', [str(root), *sys.path]):
            ready = runpy.run_path(str(root / 'upgrade-lab.py'))['userspace_ready']
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / 'serial'
            marker = b'Please press Enter to activate this console.'
            log.write_bytes(marker)
            offset = log.stat().st_size
            with log.open('ab') as stream:
                stream.write(b'GNU GRUB 2.12')
            self.assertFalse(ready(log, offset))
            with log.open('ab') as stream:
                stream.write(marker)
            self.assertTrue(ready(log, offset))


    def test_kernel_message_before_upgrade_identity(self):
        import runpy
        import sys
        from unittest.mock import patch

        root = Path(__file__).resolve().parents[1] / 'openwrt'
        with patch.object(sys, 'path', [str(root), *sys.path]):
            check = runpy.run_path(str(root / 'upgrade-lab.py'))['retained_identity']
        fields = ('25.12.6', 'x86/64', '6.12.112', 'a' * 32)
        output = '[ 10.7069] i2c_dev: i2c /dev entries driver\n' + ' '.join(fields)
        self.assertTrue(check(output, *fields))
        self.assertFalse(check(output, *fields[:3], 'b' * 32))
