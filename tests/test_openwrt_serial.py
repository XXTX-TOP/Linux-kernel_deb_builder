import importlib.util
import re
import socket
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
                    line = b''
                    while not line.endswith(b'\r'):
                        line += conn.recv(1024)
                    token = re.search(rb'__LAB_BEGIN_([a-f0-9]+)__', line)[1]
                    conn.sendall(line + b'\r\n__LAB_BEGIN_' + token + b'__\r\n\x1b[1;94mfeature unavailable\x1b[0m\r\n__LAB_END_' + token + b'__:77\r\n')

            worker = threading.Thread(target=guest)
            worker.start()
            self.assertEqual(console.run(path, "printf 'feature unavailable'; exit 77", 3), (77, 'feature unavailable'))
            worker.join()
