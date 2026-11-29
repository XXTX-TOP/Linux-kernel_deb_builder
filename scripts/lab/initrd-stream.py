"""Locate the main compressed stream after all uncompressed early newc archives."""
import sys
from pathlib import Path


def stream_offset(stream):
    codecs = ((b"\x1f\x8b", "gzip"), (b"\x02\x21\x4c\x18", "lz4"),
              (b"\x04\x22\x4d\x18", "lz4"), (b"\x28\xb5\x2f\xfd", "zstd"),
              (b"\xfd7zXZ\x00", "xz"), (b"BZh", "bzip2"))
    position = 0
    while True:
        stream.seek(position)
        head = stream.read(110)
        if not head:
            raise ValueError("Missing main compressed initramfs")
        for magic, decoder in codecs:
            if head.startswith(magic):
                return position, decoder
        if head[0] == 0:
            position += len(head) - len(head.lstrip(b"\x00"))
            continue
        if len(head) != 110 or head[:6] not in (b"070701", b"070702"):
            raise ValueError(f"Unsupported official initramfs stream at {position}")
        size = int(head[54:62], 16)
        namesize = int(head[94:102], 16)
        if namesize < 1:
            raise ValueError("Empty initramfs filename")
        data = (position + 110 + namesize + 3) & ~3
        position = (data + size + 3) & ~3


if __name__ == "__main__":
    with Path(sys.argv[1]).open("rb") as archive:
        offset, program = stream_offset(archive)
    print(offset, program)
