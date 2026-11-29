#!/usr/bin/env bash
# Exercise the native client from the exact checksum-verified release rootfs.
set -euo pipefail
feed=$(realpath "$1")
archive=$(realpath "$2")
remote=${3:-}
root=$(mktemp -d)
server=
cleanup() {
    [[ -z $server ]] || kill "$server" 2>/dev/null || true
    sudo umount -l "$root/dev" 2>/dev/null || true
    sudo rm -rf -- "$root"
}
trap cleanup EXIT
sudo tar --numeric-owner -xzf "$archive" -C "$root"
sudo mount --bind /dev "$root/dev"
sudo rm -f -- "$root/etc/resolv.conf"
sudo cp -L /etc/resolv.conf "$root/etc/resolv.conf"
sudo mkdir -p "$root/var/lock" "$root/tmp"
if [[ -z $remote ]]; then
    python3 -m http.server 18742 --bind 127.0.0.1 --directory "$feed" > "$RUNNER_TEMP/feed-requests.log" 2>&1 &
    server=$!
    remote=http://127.0.0.1:18742
    curl -fsS --retry 4 --retry-connrefused "$remote/feed.json" >/dev/null
fi
client() { sudo chroot "$root" "$@"; }
retry_client() {
    local attempt
    for attempt in 1 2 3; do
        if client "$@"; then return 0; fi
        sleep "$((attempt * 2))"
    done
    return 1
}
case "$(jq -er .format "$feed/feed.json")" in
    apk)
        sudo cp "$feed/xxtx-feed.pem" "$root/etc/apk/keys/"
        printf '%s/packages.adb\n' "$remote" | sudo tee "$root/etc/apk/repositories.d/99-xxtx.list" >/dev/null
        retry_client /usr/bin/apk update
        client /usr/bin/apk add luci-app-xxtx-upgrade xxtx-platform
        client /usr/bin/apk info -e luci-app-xxtx-upgrade xxtx-platform
        ;;
    ipk)
        sudo cp "$feed/xxtx-feed.pub" "$root/tmp/xxtx-feed.pub"
        key=$(client /usr/bin/usign -F -p /tmp/xxtx-feed.pub)
        [[ $key =~ ^[0-9a-f]{16}$ ]]
        sudo cp "$feed/xxtx-feed.pub" "$root/etc/opkg/keys/$key"
        printf 'src/gz xxtx %s\n' "$remote" | sudo tee -a "$root/etc/opkg/customfeeds.conf" >/dev/null
        retry_client /bin/opkg update
        client /bin/opkg install luci-app-xxtx-upgrade xxtx-platform
        client /bin/opkg status luci-app-xxtx-upgrade | grep -Eq '^Status: .* installed$'
        ;;
esac
sudo test -x "$root/usr/bin/xxtx-upgrade"
sudo test -s "$root/www/luci-static/resources/view/xxtx/firmware.js"
