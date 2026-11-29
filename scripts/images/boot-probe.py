"""Read the installed guest's identity over its local QEMU guest-agent socket."""
import argparse
import base64
import json
import socket
import time
from pathlib import Path


def call(stream, op, args=None):
    cmd = {"execute": op, "arguments": args or {}}
    stream.write(json.dumps(cmd).encode() + b"\n")
    response = json.loads(stream.readline())
    if "return" not in response:
        raise RuntimeError(str(response))
    return response["return"]


def wait_for_agent(path, deadline):
    while time.monotonic() < deadline:
        conn = socket.socket(socket.AF_UNIX)
        conn.settimeout(3)
        try:
            conn.connect(str(path))
            stream = conn.makefile("rwb", buffering=0)
            try:
                call(stream, "guest-ping")
            except Exception:
                stream.close()
                raise
            conn.settimeout(30)
            return conn, stream
        except (OSError, ValueError, RuntimeError):
            conn.close()
            time.sleep(2)
    raise TimeoutError("Installed guest agent did not come online")


def guest(stream, path, args):
    started = call(stream, "guest-exec", {"path": path, "arg": args, "capture-output": True})
    for _ in range(60):
        result = call(stream, "guest-exec-status", {"pid": started["pid"]})
        if result.get("exited"):
            if result.get("exitcode") != 0:
                raise RuntimeError(f"{path} {args}: {result}")
            return base64.b64decode(result.get("out-data", "")).decode().strip()
        time.sleep(1)
    raise TimeoutError(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("socket", type=Path)
    p.add_argument("release")
    p.add_argument("machine")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    conn, stream = wait_for_agent(args.socket, time.monotonic() + 420)
    with conn, stream:
        results = {
            "kernelrelease": guest(stream, "/usr/bin/uname", ["-r"]),
            "machine": guest(stream, "/usr/bin/uname", ["-m"]),
            "init": guest(stream, "/usr/bin/cat", ["/proc/1/comm"]),
            "root_fstype": guest(stream, "/usr/bin/findmnt", ["-no", "FSTYPE", "/"]),
            "firmware": guest(stream, "/usr/bin/test", ["-d", "/sys/firmware/efi"]),
            "installed": guest(stream, "/usr/bin/dpkg-query", ["-W", "-f=${db:Status-Status}", "linux-image-" + args.release]),
        }
        if [results[k] for k in ("kernelrelease", "machine", "init", "root_fstype", "installed")] != [
                args.release, args.machine, "systemd", "ext4", "installed"]:
            raise ValueError(f"Unexpected guest: {results}")
        results["firmware"] = "UEFI"
        args.output.write_text(json.dumps(results, indent=2) + "\n")
        print(json.dumps(results))
        # The disk is a test-only overlay; use a normal guest shutdown.
        stream.write(b'{"execute":"guest-shutdown","arguments":{"mode":"powerdown"}}\n')


if __name__ == "__main__":
    main()
