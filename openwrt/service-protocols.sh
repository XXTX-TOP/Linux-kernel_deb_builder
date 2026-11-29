#!/usr/bin/env bash
# Observe messages and a route on the isolated job service from the running firmware.
set -euo pipefail
container=$1 console=$2 report=$3 metadata=$4
here=$(cd "$(dirname "$0")" && pwd)
guest() { python3 "$here/network-console.py" "$console" "$1"; }
service() { docker exec "$container" "$@"; }

service apk add --no-cache rsyslog
service apk info -v rsyslog > "$report/syslog-service-version.txt"
docker exec -i "$container" sh -c 'cat > /tmp/xao-rsyslog.conf' <<'CONF'
module(load="imudp")
input(type="imudp" address="198.18.0.250" port="5514")
template(name="receipt" type="string" string="%fromhost-ip% %syslogtag% %msg%\n")
if $programname == 'xxtxlab' then action(type="omfile" file="/tmp/xao-syslog.log" template="receipt")
CONF
service rsyslogd -f /tmp/xao-rsyslog.conf -i /tmp/xao-rsyslog.pid
nonce=$(openssl rand -hex 20)
start=$SECONDS
guest "uci set system.@system[0].log_ip='198.18.0.250'; uci set system.@system[0].log_port='5514'; uci set system.@system[0].log_proto='udp'; /etc/init.d/log restart"
for attempt in {1..12}; do
    guest "logger -t xxtxlab 'guest-$nonce'"
    sudo ip netns exec wrt-lan logger --udp --server 198.18.0.250 --port 5514 -t xxtxlab "lan-$nonce"
    if service cat /tmp/xao-syslog.log > "$report/syslog-received.log" 2>/dev/null &&
        grep -Fq "guest-$nonce" "$report/syslog-received.log" && grep -Fq "lan-$nonce" "$report/syslog-received.log"; then break; fi
    echo "Waiting for both syslog senders ($attempt/12)"
    sleep 1
done
grep -Fq "guest-$nonce" "$report/syslog-received.log" && grep -Fq "lan-$nonce" "$report/syslog-received.log" || exit 1
printf 'UDP syslog from guest and routed LAN\t%s\n' "$((SECONDS-start))" >> "$report/passed.tsv"

if ! jq -e '.features | index("routing") != null' "$metadata" >/dev/null; then
    printf 'FRRouting BGP prefix exchange\tSKIP\t0\tFirmware selection does not include routing\n' >> "$report/feature-tests.tsv"
    exit 0
fi
start=$SECONDS
service apk add --no-cache frr
service apk info -v frr > "$report/bgp-service-version.txt"
guest_addr=$(guest "ubus call network.interface.wan status | jsonfilter -e '@[\"ipv4-address\"][0].address'" | tr -d '\r' | awk '/^198\.18\.0\.[0-9]+$/{print}')
[[ $guest_addr =~ ^198\.18\.0\.(1[0-9]|20)$ ]]
# Documentation prefix and private ASNs remain on the disposable WAN. Neither speaker installs kernel routes.
cat > "$report/bgp-peer.conf" <<EOF
router bgp 64512
 bgp router-id 198.18.0.250
 no bgp ebgp-requires-policy
 neighbor $guest_addr remote-as 64513
 neighbor $guest_addr port 1179
 neighbor $guest_addr ebgp-multihop 2
 neighbor $guest_addr timers connect 3
 address-family ipv4 unicast
  neighbor $guest_addr activate
 exit-address-family
EOF
cat > "$report/bgp-guest.conf" <<'EOF'
router bgp 64513
 bgp router-id 198.18.0.249
 no bgp ebgp-requires-policy
 no bgp network import-check
 neighbor 198.18.0.250 remote-as 64512
 neighbor 198.18.0.250 port 1179
 neighbor 198.18.0.250 ebgp-multihop 2
 neighbor 198.18.0.250 timers connect 3
 address-family ipv4 unicast
  neighbor 198.18.0.250 activate
  network 203.0.113.0/24
 exit-address-family
EOF
docker cp "$report/bgp-peer.conf" "$container:/tmp/xao-bgp.conf"
service sh -ec 'mkdir -p /run/frr; daemon=$(command -v bgpd || find /usr/lib -name bgpd -print -quit); "$daemon" -S -n -Z -d -p 1179 -f /tmp/xao-bgp.conf -i /tmp/xao-bgp.pid'
docker cp "$report/bgp-guest.conf" "$container:/usr/share/nginx/html/bgp-$nonce.conf"
expected=$(sha256sum "$report/bgp-guest.conf" | cut -d' ' -f1)
guest "uci set firewall.xao_bgp=rule; uci set firewall.xao_bgp.src=wan; uci set firewall.xao_bgp.src_ip=198.18.0.250; uci set firewall.xao_bgp.dest_port=1179; uci set firewall.xao_bgp.proto=tcp; uci set firewall.xao_bgp.target=ACCEPT; /etc/init.d/firewall reload"
guest "set -e; mkdir -p /var/run/frr; uclient-fetch -qO /tmp/xao-bgp.conf http://198.18.0.250/bgp-$nonce.conf; echo '$expected  /tmp/xao-bgp.conf' | sha256sum -c -; bgp=\$(command -v bgpd || find /usr/lib -name bgpd | head -1); \"\$bgp\" -S -n -Z -d -p 1179 -f /tmp/xao-bgp.conf -i /tmp/xao-bgp.pid"
for attempt in {1..36}; do
    service vtysh -d bgpd -c 'show bgp ipv4 unicast 203.0.113.0/24 json' > "$report/bgp-routes.json" || true
    if jq -e --arg peer "$guest_addr" '
        .prefix=="203.0.113.0/24" and any(.paths[]?; .valid and .peer.peerId==$peer and .aspath.string=="64513")' "$report/bgp-routes.json" >/dev/null; then
        printf 'FRRouting BGP prefix exchange\t%s\n' "$((SECONDS-start))" >> "$report/passed.tsv"
        exit 0
    fi
    echo "Waiting for the guest BGP prefix ($attempt/36)"
    sleep 2
done
service vtysh -d bgpd -c 'show bgp summary json' > "$report/bgp-summary.json" || true
guest "vtysh -d bgpd -c 'show bgp summary json'; netstat -lnt; ip route get 198.18.0.250" > "$report/bgp-guest-status.txt" || true
service vtysh -d bgpd -c "show bgp neighbor $guest_addr json" > "$report/bgp-peer-status.json" || true
exit 1
