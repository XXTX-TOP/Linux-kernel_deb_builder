"""Check native background QEMU and a loopback download before the runner stops each service."""
import argparse
import hashlib
import http.client
import json
import socket
import time
from pathlib import Path


def qmp_command(stream, command):
    stream.write((json.dumps({"execute": command, "id": command}) + "\n").encode())
    stream.flush()
    while True:
        line = stream.readline()
        if not line:
            raise RuntimeError("QMP closed before replying")
        item = json.loads(line)
        if item.get("id") == command:
            if "error" in item:
                raise RuntimeError(str(item["error"]))
            return item["return"]


def probe(args):
    deadline = time.monotonic() + 30
    while not args.socket.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(10)
        client.connect(str(args.socket))
        with client.makefile("rwb") as stream:
            greeting = json.loads(stream.readline())["QMP"]
            qmp_command(stream, "qmp_capabilities")
            before = qmp_command(stream, "query-status")
            cpus = qmp_command(stream, "query-cpus-fast")
            qmp_command(stream, "cont")
            after = qmp_command(stream, "query-status")
    if before["running"] or not after["running"] or not cpus:
        raise RuntimeError("QEMU did not make the requested run-state transition")
    expected = hashlib.sha256(args.payload.read_bytes()).digest()
    started = time.monotonic()
    connection = http.client.HTTPConnection("127.0.0.1", args.port, timeout=20)
    try:
        connection.request("GET", "/" + args.payload.name)
        response = connection.getresponse()
        payload = response.read()
        if response.status != 200 or hashlib.sha256(payload).digest() != expected:
            raise RuntimeError("Loopback service returned the wrong payload")
    finally:
        connection.close()
    elapsed = time.monotonic() - started
    return {"qemu": greeting["version"], "state_before": before["status"], "state_after": after["status"],
            "vcpus": len(cpus), "http_bytes": len(payload), "http_seconds": elapsed,
            "loopback_mib_per_second": len(payload) / 1024**2 / elapsed, "sha256": expected.hex()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", type=Path)
    parser.add_argument("payload", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", type=int, default=18178)
    args = parser.parse_args()
    args.output.write_text(json.dumps(probe(args), indent=2) + "\n")
