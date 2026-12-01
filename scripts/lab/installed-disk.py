"""Install a trial observer in the writable configuration of a disposable guest disk."""
import argparse
import json
import os
import re
from pathlib import Path


UNIT = "xxtx-installed-trial.service"
UNIT_TEXT = b"""[Unit]
Description=Observe the installed kernel and deployment
After=local-fs.target dbus.service
Wants=dbus.service
RequiresMountsFor=/boot
SuccessAction=poweroff
FailureAction=poweroff
[Service]
Type=exec
ExecStart=/bin/bash /etc/xxtx-lab/installed-observe
StandardOutput=journal+console
StandardError=journal+console
"""


def install_observer(g, etc, args):
    real = g.realpath(etc)
    if "/usr/" in real or "/repo/objects/" in real:
        return False
    units = etc + "/systemd/system"
    if not g.is_dir(units):
        return False
    files = etc + "/xxtx-lab"
    g.mkdir_p(files)
    g.upload(str(Path(__file__).with_name("installed-observe.sh")), files + "/installed-observe")
    g.upload(str(Path("xxtx-lab-marker.deb").resolve()), files + "/marker.deb")
    if os.environ.get("PROJECT_BUNDLE"):
        bundle = Path(os.environ["PROJECT_BUNDLE"])
        image, = bundle.glob("linux-image-*.deb")
        release = json.loads((bundle / "build-info.json").read_text())["kernelrelease"]
        if args.stage == "base":
            g.upload(str(image), files + "/image.deb")
        g.write(files + "/project-release", (release + "\n").encode())
        g.upload(str(Path(__file__).with_name("installed-project-ostree.sh")), files + "/project-ostree")
        (args.output / "expected-project-release").write_text(release + "\n")
    g.write(files + "/stage", f"{args.stage} {args.family}\n".encode())
    g.write(units + "/" + UNIT, UNIT_TEXT)
    wants = units + "/multi-user.target.wants"
    g.mkdir_p(wants)
    g.ln_sf("../" + UNIT, wants + "/" + UNIT)
    return True


def observe_kernel_lines(text, bls=False):
    new = []
    changed = False
    for line in text.splitlines():
        directive = r"^\s*options\s+" if bls else r"^\s*linux(?:efi)?\s+"
        if re.match(directive, line) and f"systemd.wants={UNIT}" not in line:
            line += f" console=tty0 console=ttyS0,115200 systemd.wants={UNIT}"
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
    observers = []
    roots = {}
    args.output.mkdir(exist_ok=True)
    try:
        for device, fstype in filesystems.items():
            if fstype not in ("ext4", "ext3", "vfat", "xfs", "btrfs"):
                continue
            g.mount(device, "/")
            try:
                roots[device] = g.ls("/")
                etc_dirs = ["/etc", *g.glob_expand("/ostree/deploy/*/deploy/*/etc")]
                for etc in etc_dirs:
                    if g.is_dir(etc) and install_observer(g, etc, args):
                        observers.append([device, etc])
                for boot in ("/boot", ""):
                    cfg = boot + "/grub/grub.cfg"
                    confs = [cfg] if g.is_file(cfg) else []
                    confs += g.glob_expand(boot+"/loader/entries/*.conf")
                    for conf in confs:
                        original = g.read_file(conf).decode(errors="strict")
                        (args.output / f"{args.stage}-{device.split('/')[-1]}-{Path(conf).name}").write_text(original)
                        updated, change = observe_kernel_lines(original, bls=conf.endswith(".conf"))
                        if change:
                            g.write(conf, updated.encode())
                        if f"systemd.wants={UNIT}" not in updated:
                            continue
                        entries.append([device, conf])
            finally:
                g.umount_all()
    finally:
        g.close()
        (args.output / f"{args.stage}-disk.json").write_text(json.dumps({"filesystems":filesystems,"loader_entries":entries,"observers":observers,"roots":roots},indent=2)+"\n")
    if not observers:
        raise ValueError("Installed disk has no writable systemd configuration; see disk inventory")
    if not entries:
        raise ValueError("Installer did not produce a kernel entry on the target disk; see the disk and serial logs")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("disk",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("family",choices=("deepin","openkylin"))
    p.add_argument("stage",choices=("base","updated","rollback"))
    instrument(p.parse_args())
