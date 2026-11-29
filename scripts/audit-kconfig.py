#!/usr/bin/env python3
"""Report the resolved Kconfig symbols and verify the profile's boot requirements."""

import argparse
import re
from pathlib import Path

BOOT = ("BLK_DEV_INITRD", "RD_GZIP", "BINFMT_ELF", "DEVTMPFS", "MODULES", "PRINTK", "PROC_FS", "SYSFS")
ARCH_BOOT = {
    "amd64": ("X86_64", "SERIAL_8250_CONSOLE"),
    "arm64": ("ARM64", "SERIAL_AMBA_PL011_CONSOLE"),
}
VM = ("VIRTIO_PCI", "VIRTIO_BLK", "VIRTIO_NET", "SCSI_VIRTIO", "BLK_DEV_SD", "EXT4_FS", "INET", "CGROUPS")
FEATURES = (
    "TCP_CONG_BBR", "LRU_GEN", "ZRAM", "ZSWAP", "WIREGUARD", "BPF_SYSCALL", "BPF_JIT",
    "XDP_SOCKETS", "BTRFS_FS", "NTFS3_FS", "KVM", "VFIO", "IOMMU_SUPPORT", "DAMON",
    "PREEMPT_DYNAMIC", "SCHED_CLASS_EXT", "USB4", "THUNDERBOLT",
)


def audit(config: Path, arch: str, profile: str, output: Path) -> None:
    resolved = {}
    for line in config.read_text().splitlines():
        entry = re.fullmatch(r"CONFIG_([A-Z0-9_]+)=(.*)", line)
        if entry:
            resolved[entry[1]] = entry[2]
        else:
            off = re.fullmatch(r"# CONFIG_([A-Z0-9_]+) is not set", line)
            if off:
                resolved[off[1]] = "n"
    required: tuple[str, ...] = BOOT + ARCH_BOOT[arch]
    if profile == "minimal":
        required += VM + (("PCI_HOST_GENERIC", "VIRTIO_MMIO") if arch == "arm64" else ("ACPI",))
    if profile == "balanced":
        required += ("EXT4_FS", "BLK_DEV_NVME", "BLK_DEV_SD", "VIRTIO_PCI", "VIRTIO_BLK", "VIRTIO_NET")
    lines = ["symbol\tresolved\trequirement"]
    for symbol in dict.fromkeys((*required, *FEATURES)):
        lines.append(f"CONFIG_{symbol}\t{resolved.get(symbol, 'absent')}\t{'y' if symbol in required else 'report'}")
    output.write_text("\n".join(lines) + "\n")
    missing = [f"CONFIG_{sym}={resolved.get(sym, 'absent')}" for sym in required if resolved.get(sym) != "y"]
    if missing:
        raise ValueError("Boot-critical options must be built in: " + ", ".join(missing))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=ARCH_BOOT)
    parser.add_argument("profile", choices=("generic", "balanced", "minimal"))
    parser.add_argument("config", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        audit(args.config, args.arch, args.profile, args.report)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
