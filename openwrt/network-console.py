#!/usr/bin/env python3
"""Run a lab-owned command on the throwaway VM's local serial console."""
import os
import re
import secrets
import shlex
import socket
import sys
import time


def run(console, command, timeout=45):
    token = secrets.token_hex(12)
    start = f'__LAB_BEGIN_{token}__'
    stop = f'__LAB_END_{token}__'
    # The tty echoes this command. Only standalone markers in the actual output count.
    line = f"printf '\\n%s\\n' {start}; sh -c {shlex.quote(command)}; printf '\\n%s:%d\\n' {stop} \"$?\"\r"
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(timeout)
        sock.connect(os.fspath(console))
        sock.sendall(b'\r')
        time.sleep(0.5)
        sock.sendall(line.encode())
        end = time.monotonic() + timeout
        output = bytearray()
        while time.monotonic() < end and len(output) < 1024 * 1024:
            sock.settimeout(max(0.1, end - time.monotonic()))
            chunk = sock.recv(8192)
            if not chunk:
                break
            output.extend(chunk)
            text = output.decode(errors='replace').replace('\r', '')
            result = re.search(rf'^{start}\n(.*?)\n{stop}:(\d{{1,3}})$', text, re.M | re.S)
            if result:
                return int(result[2]), re.sub(r'\x1b\[[0-9;]*m', '', result[1])
    raise RuntimeError('OpenWrt local serial console did not return a complete result')


if __name__ == '__main__':
    code, out = run(*sys.argv[1:3])
    print(out)
    sys.exit(code)
