#!/bin/sh
# Executed by the Live system's systemd, after the real root filesystem was mounted.
set -eu
exec >/dev/ttyS0 2>&1
# shellcheck source=/dev/null
. /etc/os-release
id=$(printf '%s' "$ID" | tr '[:upper:]' '[:lower:]')
test "$(cat /proc/1/comm)" = systemd
test ! -e /etc/initrd-release
test -d /sys/firmware/efi
printf '\nXXTX_UEFI_LIVE %s\n' "$(uname -r)"
printf '\nXXTX_LIVE %s %s %s %s\n' "$id" "${VERSION_ID:-unknown}" "$(uname -r)" "$(findmnt -nr -o FSTYPE /)"
cat /etc/os-release
findmnt / /boot /usr || true
# The Live display manager may be absent or stalled; keep this optional
# measurement bounded even if logind's D-Bus calls block under emulation.
case "$id" in deepin) desktop_wait=180;; *) desktop_wait=45;; esac
timeout "$desktop_wait" sh -c '
    while :; do
        for item in $(timeout 2 loginctl list-sessions --no-legend 2>/dev/null | awk "{print \$1}"); do
            values=$(timeout 2 loginctl show-session "$item" -p Active -p Type -p Class 2>/dev/null) || continue
            printf "%s\n" "$values" | grep -Fxq Active=yes || continue
            type=$(printf "%s\n" "$values" | sed -n "s/^Type=//p")
            case "$type" in x11|wayland) ;; *) continue;; esac
            if printf "%s\n" "$values" | grep -Fxq Class=user; then
                printf "\nXXTX_DESKTOP %s user\n" "$type"
                touch /run/xxtx-desktop-observed; exit
            fi
            if printf "%s\n" "$values" | grep -Fxq Class=greeter; then
                printf "\nXXTX_GREETER %s\n" "$type"
            fi
        done
        sleep 2
    done' || true
if [ ! -e /run/xxtx-desktop-observed ]; then
    echo XXTX_DISPLAY_DIAGNOSTIC
    timeout 5 systemctl show display-manager.service -p ActiveState -p SubState -p Result || true
    timeout 5 loginctl list-sessions --no-legend || true
    timeout 5 journalctl -b --no-pager -n 18 -u lightdm.service || true
    if [ -r /var/log/lightdm/lightdm.log ]; then tail -18 /var/log/lightdm/lightdm.log; fi
fi
printf '\nXXTX_LIVE_END %s\n' "$(uname -r)"
sync
systemctl --no-block poweroff
