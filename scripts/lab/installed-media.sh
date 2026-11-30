#!/usr/bin/env bash
# Add only unattended-install answers to a copy of the digest-verified ISO.
set -euo pipefail
family=$1
case "$family" in
    deepin)
        xorriso -osirrox on -indev media.iso -extract /oem/settings.ini oem.ini
        chmod u+w oem.ini
        python3 - <<'PY'
from configparser import ConfigParser
from pathlib import Path
p=Path("oem.ini")
cfg=ConfigParser(interpolation=None,strict=False)
cfg.optionxform=str
cfg.read(p)
section=cfg["General"]
section.update({"DI_INSTALL_MODE":'"auto-no-first-boot"', "DI_PARTITION_TYPE":"0",
                "DI_DEVICE_LIST":'"/dev/vdb"', "DI_ENABLE_AUTO_SELECT_DISK":"true",
                "DI_REBOOT_AFTER_SETUP":"true", "DI_PRIVACY_POLICY":"true",
                "DI_USERNAME":'"labuser"', "DI_HOSTNAME":'"xxtx-deepin-lab"',
                "DI_IMMUTABLE_SYSTEM":"true"})
with p.open("w") as f: cfg.write(f)
PY
        xorriso -indev media.iso -outdev install.iso -map oem.ini /oem/settings.ini -boot_image any replay
        ;;
    openkylin)
        # The automatic backend reads /cdrom/ky-installer.cfg before partitioning.
        umask 077
        guest_password=$(openssl rand -hex 20)
        cat > ky-installer.cfg <<ANSWERS
[config]
automatic-installation=1
devpath=/dev/vdb
new-root=/target
disk-custom=false
enable-swapfile=false
ostree_value=true
factory-backup=0
hostname=xxtx-openkylin-lab
language=en_US
timezone=Asia/Shanghai
username=labuser
password=@ByteArray($guest_password)
autologin=0
reboot=1
ANSWERS
        xorriso -indev media.iso -outdev install.iso -map ky-installer.cfg /ky-installer.cfg -boot_image any replay
        ;;
    *) exit 2 ;;
esac
