"""Remove the previous APKv2 signature and separate its signed control member from its unchanged payload."""
import io
import shutil
import sys
import tarfile
import zlib
from pathlib import Path

LIMIT = 8 * 1024**2


def member(blob):
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    data = decoder.decompress(blob, LIMIT)
    if not decoder.eof or not data:
        raise ValueError("Missing or oversized APKv2 header member")
    return data, len(blob) - len(decoder.unused_data)


def split(source, directory):
    with source.open("rb") as apk:
        headers = apk.read(LIMIT)
        signature, start = member(headers)
        with tarfile.open(fileobj=io.BytesIO(signature), mode="r:") as tar:
            names = tar.getnames()
            if len(names) != 1 or not names[0].startswith(".SIGN."):
                raise ValueError("Unexpected APKv2 signature member")
        control, size = member(headers[start:])
        with tarfile.open(fileobj=io.BytesIO(control), mode="r:") as tar:
            if ".PKGINFO" not in tar.getnames():
                raise ValueError("Missing APK control metadata")
        apk.seek(start + size)
        if apk.read(2) != b"\x1f\x8b":
            raise ValueError("Missing APK payload")
        apk.seek(start + size)
        (directory / "control.gz").write_bytes(headers[start:start + size])
        with (directory / "payload.gz").open("wb") as out:
            shutil.copyfileobj(apk, out)


if __name__ == "__main__":
    split(Path(sys.argv[1]), Path(sys.argv[2]))
