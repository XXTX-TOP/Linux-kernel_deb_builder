#!/usr/bin/env bash
# Local serial console and a throwaway LAN namespace are the only endpoints.
set -euo pipefail
console=$1 metadata=$2 out=$3 temp=$4
here=$(cd "$(dirname "$0")" && pwd)
lan=(sudo ip netns exec wrt-lan)
guest() { python3 "$here/network-console.py" "$console" "$1"; }
requested() { jq -e --arg feature "$1" '.features | index($feature) != null' "$metadata" >/dev/null; }
failures=0
run_case() {
    local name=$1 feature=$2 fn=$3 start=$SECONDS rc status detail
    set +e
    (set -e; "$fn") > "$out/$fn.log" 2>&1
    rc=$?
    set -e
    case $rc in
        0) status=PASS; detail="Verified in isolated OpenWrt network" ;;
        77) if [[ -n $feature ]] && requested "$feature"; then
                status=FAIL; detail="Explicitly requested feature is unavailable"; failures=$((failures+1))
            else
                status=SKIP; detail="Required firmware feature is absent (see $fn.log)"
            fi ;;
        *) status=FAIL; detail="Isolated check exited $rc (see $fn.log)"; failures=$((failures+1)) ;;
    esac
    printf '%s\t%s\t%s\t%s\n' "$name" "$status" "$((SECONDS-start))" "$detail" >> "$out/feature-tests.tsv"
}
ipv6() {
    local target
    target=$(guest "ip -6 addr show dev br-lan" | awk '/inet6 fe80:/{sub(/\/.*/, "", $2);print $2;exit}')
    [[ $target =~ ^fe80:[0-9A-Fa-f:]+$ ]]
    "${lan[@]}" ping -6 -I eth0 -c 3 -W 4 "$target"
}
vlan() {
    guest 'test -d /sys/module/8021q || modprobe 8021q 2>/dev/null || exit 77'
    "${lan[@]}" ip link add link eth0 name lan.42 type vlan id 42
    "${lan[@]}" ip link set lan.42 up
    "${lan[@]}" ip addr add 198.19.42.2/30 dev lan.42
    guest 'ip link add link br-lan name lab42 type vlan id 42 && ip addr add 198.19.42.1/30 dev lab42 && ip link set lab42 up && ping -I lab42 -c 3 -W 3 198.19.42.2'
}
wireguard() {
    guest 'command -v wg >/dev/null || exit 77'
    local host_public guest_public
    umask 077
    wg genkey > "$temp/wg-lan.key"
    host_public=$(wg pubkey < "$temp/wg-lan.key")
    guest_public=$(guest 'umask 077; wg genkey > /tmp/lab-wg-key && wg pubkey < /tmp/lab-wg-key')
    [[ $guest_public =~ ^[A-Za-z0-9+/]{43}=$ && $host_public =~ ^[A-Za-z0-9+/]{43}=$ ]]
    "${lan[@]}" ip link add labwg type wireguard
    "${lan[@]}" ip addr add 198.19.43.2/30 dev labwg
    "${lan[@]}" wg set labwg private-key "$temp/wg-lan.key" listen-port 51821 peer "$guest_public" allowed-ips 198.19.43.1/32
    "${lan[@]}" ip link set labwg up
    local addr; addr=$(awk '$1=="bound"{print $2;exit}' "$out/lease-events")
    [[ $addr =~ ^192\.168\.1\.[0-9]{1,3}$ ]]
    guest "ip link add labwg type wireguard && ip addr add 198.19.43.1/30 dev labwg && wg set labwg private-key /tmp/lab-wg-key peer '$host_public' allowed-ips 198.19.43.2/32 endpoint '$addr:51821' && ip link set labwg up && ping -I labwg -c 3 -W 3 198.19.43.2"
    "${lan[@]}" wg show labwg latest-handshakes | awk '$2>0 {ok=1} END {exit !ok}'
}
pppoe() {
    guest 'command -v pppd >/dev/null || exit 77; set -- /usr/lib/pppd/*/*pppoe*.so; test -f "$1" || exit 77; pppd dryrun plugin "$1" nic-eth1 noauth nodetach'
}
sqm() {
    guest 'command -v tc >/dev/null && test -d /usr/lib/sqm || exit 77; tc qdisc replace dev lo root cake bandwidth 8mbit && tc -s qdisc show dev lo | grep "qdisc cake" && tc qdisc del dev lo root'
}
identity() {
    local running expected
    expected=$(jq -er '[.version,.target,.kernel.version] | join(" ")' "$metadata")
    running=$(guest '. /etc/openwrt_release; printf "%s %s %s %s" "$DISTRIB_ID" "$DISTRIB_RELEASE" "$DISTRIB_TARGET" "$(uname -r)"')
    [[ $running == "ImmortalWrt $expected" ]]
}
if jq -e '.distribution == "immortalwrt"' "$metadata" >/dev/null; then
    run_case 'ImmortalWrt release identity over serial' '' identity
fi
run_case 'IPv6 LAN link-local reachability' '' ipv6
run_case '802.1Q tagged LAN packets' '' vlan
run_case 'WireGuard peer handshake and encrypted ping' wireguard wireguard
run_case 'PPPoE native plugin options' '' pppoe
run_case 'SQM CAKE queue configuration' sqm sqm
(( failures == 0 ))
