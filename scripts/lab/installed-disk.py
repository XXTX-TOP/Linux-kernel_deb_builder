"""Instrument only a disposable installed disk's GRUB command lines and /boot observer."""
import argparse
import json
import re
from pathlib import Path


def observe_kernel_lines(text):
    new = []
    changed = False
    for line in text.splitlines():
        if re.match(r"^\s*(?:linux(?:efi)?|options)\s+", line) and "systemd.run=/boot/xxtx-observe" not in line:
            line += " console=tty0 console=ttyS0,115200 systemd.run=/boot/xxtx-observe systemd.run_success_action=poweroff systemd.run_failure_action=poweroff"
            changed = True
        new.append(line)
    return "\n".join(new)+"\n", changed


def instrument(args):
    import guestfs
    g = guestfs.GuestFS(python_return_dict=True)
    g.add_drive_opts(str(args.disk), format="qcow2", readonly=False)
    g.launch()
    filesystems = g.list_filesystems()
    entries = []
    args.output.mkdir(exist_ok=True)
    try:
        for device, fstype in filesystems.items():
            if fstype not in ("ext4", "ext3", "vfat", "xfs", "btrfs"):
                continue
            g.mount(device, "/")
            try:
                for boot in ("/boot", ""):
                    cfg = boot + "/grub/grub.cfg"
                    confs = [cfg] if g.is_file(cfg) else []
                    confs += g.glob_expand(boot+"/loader/entries/*.conf")
                    for conf in confs:
                        original = g.read_file(conf).decode(errors="strict")
                        (args.output / f"{args.stage}-{device.split('/')[-1]}-{Path(conf).name}").write_text(original)
                        updated, change = observe_kernel_lines(original)
                        if change:
                            g.write(conf, updated.encode())
                        if "systemd.run=/boot/xxtx-observe" not in updated:
                            continue
                        entries.append([device, conf])
                        g.upload(str(Path(__file__).with_name("installed-observe.sh")), boot+"/xxtx-observe")
                        g.chmod(0o755, boot+"/xxtx-observe")
                        g.write(boot+"/xxtx-stage",(args.stage+" "+args.family+"\n").encode())
                        g.upload(str(Path("xxtx-lab-marker.deb").resolve()),boot+"/xxtx-lab-marker.deb")
            finally:
                g.umount_all()
    finally:
        g.close()
        (args.output / f"{args.stage}-disk.json").write_text(json.dumps({"filesystems":filesystems,"loader_entries":entries},indent=2)+"\n")
    if not entries:
        raise ValueError("Installer did not produce a kernel entry on the target disk; see the disk and serial logs")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("disk",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("family",choices=("deepin","openkylin"))
    p.add_argument("stage",choices=("base","updated","rollback"))
    instrument(p.parse_args())
