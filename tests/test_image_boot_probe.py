"""Run the disk boot inspector against a local guest-agent protocol fixture."""
import base64
import io
import json
from pathlib import Path
import runpy
import socket
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

PROBE = Path(__file__).resolve().parents[1] / "scripts/images/boot-probe.py"


class BootProbeTests(unittest.TestCase):
    def validate_guest(self, root, release="7.3.7-test", secure=1):
        # The socket protocol, main argument handling and output validation all run normally.
        packets = []
        failures = []
        path = root / "qga.sock"
        output = root / "receipt.json"
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(path))
            server.listen(1)

            def respond():
                try:
                    conn, _ = server.accept()
                    with conn, conn.makefile("rwb", buffering=0) as stream:
                        result = ""
                        for line in stream:
                            message = json.loads(line)
                            op = message["execute"]
                            args = message.get("arguments", {})
                            packets.append(op)
                            if op == "guest-shutdown":
                                break
                            if op == "guest-ping":
                                data = {}
                            elif op == "guest-exec":
                                program, argv = args["path"], args["arg"]
                                if program.endswith("/base64"):
                                    variable = secure if "/SecureBoot-" in argv[-1] else 0
                                    result = base64.b64encode(bytes([7, 0, 0, 0, variable])).decode()
                                else:
                                    replies = {"uname": release if argv == ["-r"] else "aarch64", "test": "",
                                               "cat": "systemd", "findmnt": "ext4", "dpkg-query": "installed"}
                                    result = replies[program.rsplit("/", 1)[-1]]
                                data = {"pid": 31}
                            else:
                                self.assertEqual(("guest-exec-status", 31), (op, args["pid"]))
                                data = {"exited": True, "exitcode": 0, "out-data": base64.b64encode(result.encode()).decode()}
                            stream.write(json.dumps({"return": data}).encode() + b"\n")
                except Exception as error:
                    failures.append(error)

            worker = Thread(target=respond, daemon=True)
            worker.start()
            try:
                with patch.object(sys, "argv", [str(PROBE), str(path), "7.3.7-test", "aarch64", str(output),
                                                "--secure-boot", "true"]):
                    runpy.run_path(str(PROBE), run_name="__main__")
            finally:
                worker.join(timeout=2)
                self.assertFalse(worker.is_alive())
                self.assertEqual([], failures)
        return json.loads(output.read_text()), packets

    def test_secure_boot_requires_running_kernel_and_enforcing_firmware(self):
        # The short temporary path also works under macOS' UNIX socket path limit.
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            receipt, packets = self.validate_guest(Path(tmp))
            self.assertEqual({"SecureBoot": 1, "SetupMode": 0}, receipt["firmware_variables"])
            self.assertEqual("guest-shutdown", packets[-1])
        for arguments in ({"release": "vendor-kernel"}, {"secure": 0}):
            with self.subTest(arguments=arguments), tempfile.TemporaryDirectory(dir="/tmp") as tmp:
                with self.assertRaises(ValueError):
                    self.validate_guest(Path(tmp), **arguments)
                self.assertFalse((Path(tmp) / "receipt.json").exists())

    def test_failed_or_timed_out_guest_command_yields_no_output(self):
        module = runpy.run_path(str(PROBE))
        with self.assertRaisesRegex(RuntimeError, "Guest agent error"):
            class Rejected(io.BytesIO):
                def readline(self):
                    return b'{"error":"Guest agent error"}\n'
            module["call"](Rejected(), "guest-ping")
        state = module["guest"].__globals__
        for result, exc in (({"exitcode": 6, "exited": True}, RuntimeError), ({"exited": False}, TimeoutError)):
            answers = [{"pid": 5}, *([result] * 60)]
            with patch.dict(state, call=lambda *args: answers.pop(0)), patch.object(state["time"], "sleep"), self.assertRaises(exc):
                module["guest"](None, "/usr/bin/test", [])
