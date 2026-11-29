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
for _ in $(seq 1 60); do
    session=$(loginctl list-sessions --no-legend 2>/dev/null | awk '{print $1}')
    for item in $session; do
        type=$(loginctl show-session "$item" -p Type --value 2>/dev/null || true)
        active=$(loginctl show-session "$item" -p Active --value 2>/dev/null || true)
        class=$(loginctl show-session "$item" -p Class --value 2>/dev/null || true)
        if [ "$active" = yes ] && { [ "$type" = x11 ] || [ "$type" = wayland ]; }; then
            case "$class" in
                user) printf 'XXTX_DESKTOP %s user\n' "$type";;
                greeter) printf 'XXTX_GREETER %s\n' "$type";;
                *) continue;;
            esac
            if [ "$class" = user ]; then break 2; fi
        fi
    done
    sleep 3
done
printf 'XXTX_LIVE_END %s\n' "$(uname -r)"
sync
systemctl --no-block poweroff
