#!/usr/bin/env bash
# Two offline namespaces. The only route from the client to the server crosses the guest.
set -euo pipefail
src=$(realpath "$1")
out=$(realpath -m "$2")
target=$3
mkdir -p "$out"
case "$target" in
  x86/64) suffix=ext4-combined.img.gz; qemu=(qemu-system-x86_64 -machine q35 -cpu max) ;;
  armsr/armv8) suffix=ext4-combined-efi.img.gz; qemu=(qemu-system-aarch64 -machine virt -cpu cortex-a57 -bios /usr/share/qemu-efi-aarch64/QEMU_EFI.fd) ;;
  *) exit 2 ;;
esac
disk=$(mktemp)
vm='' server=''
cleanup() {
    if [[ -n $vm ]]; then kill "$vm" 2>/dev/null || true; wait "$vm" 2>/dev/null || true; fi
    if [[ -n $server ]]; then sudo kill "$server" 2>/dev/null || true; fi
    for side in lan wan; do
        for pid in $(sudo ip netns pids "wrt-$side" 2>/dev/null); do sudo kill "$pid" || true; done
        sudo ip netns del "wrt-$side" 2>/dev/null || true
        sudo ip link del "wbr-$side" 2>/dev/null || true
        sudo ip link del "wtap-$side" 2>/dev/null || true
    done
    rm -f "$disk"
}
trap cleanup EXIT
shopt -s nullglob
images=("$src"/*-"$suffix")
[[ ${#images[@]} == 1 ]]
gzip -dc "${images[0]}" > "$disk"
for side in lan wan; do
    sudo ip netns add "wrt-$side"
    sudo ip link add "wbr-$side" type bridge
    sudo ip tuntap add dev "wtap-$side" mode tap user "$(id -un)"
    sudo ip link add "wpeer-$side" type veth peer name eth0 netns "wrt-$side"
    for nic in "wtap-$side" "wpeer-$side"; do
        sudo ip link set "$nic" master "wbr-$side"
        sudo ip link set "$nic" up
    done
    sudo ip link set "wbr-$side" up
    sudo ip -n "wrt-$side" link set lo up
    sudo ip -n "wrt-$side" link set eth0 up
done
wan=(sudo ip netns exec wrt-wan)
lan=(sudo ip netns exec wrt-lan)
sudo ip -n wrt-wan addr add 198.18.0.1/24 dev eth0
"${wan[@]}" dnsmasq --conf-file=/dev/null --interface=eth0 --bind-interfaces --no-resolv \
    --address=/bench.test/198.18.0.1 --dhcp-range=198.18.0.10,198.18.0.20,10m --pid-file="$out/wan-dhcp.pid"
"${qemu[@]}" -smp 2 -m 768 -display none -serial "file:$out/serial.log" -monitor none -no-reboot \
    -drive "file=$disk,format=raw,if=virtio" \
    -netdev tap,id=lan,ifname=wtap-lan,script=no,downscript=no -device virtio-net-pci,netdev=lan,mac=52:54:00:00:11:01 \
    -netdev tap,id=wan,ifname=wtap-wan,script=no,downscript=no -device virtio-net-pci,netdev=wan,mac=52:54:00:00:11:02 &
vm=$!
start=$SECONDS
# This hook affects only the throwaway LAN namespace, including its routes.
hook="$out/lease.sh"
cat > "$hook" <<'HOOK'
#!/bin/sh
case "$1" in
  bound|renew)
    ip addr replace "$ip/24" dev "$interface"
    ip route replace default via "${router%% *}"
    ;;
esac
HOOK
chmod +x "$hook"
timeout 240 "${lan[@]}" udhcpc -q -f -i eth0 -s "$hook" -t 120 -T 2 > "$out/dhcp.log" 2>&1
sudo ip -n wrt-lan -j addr show dev eth0 | tee "$out/lease.json"
printf 'LAN DHCP\t%s\n' "$((SECONDS-start))" >> "$out/passed.tsv"
start=$SECONDS
"${lan[@]}" ping -c 5 -W 2 198.18.0.1 > "$out/nat-ping.txt"
# WAN has no route to private LAN. Successful replies establish source NAT on this topology.
printf 'IPv4 NAT forwarding\t%s\n' "$((SECONDS-start))" >> "$out/passed.tsv"
start=$SECONDS
"${lan[@]}" dig +tries=3 +time=4 @192.168.1.1 bench.test A > "$out/dns.txt"
grep -Eq '^bench\.test\..*IN[[:space:]]+A[[:space:]]+198\.18\.0\.1' "$out/dns.txt"
printf 'Forwarded DNS\t%s\n' "$((SECONDS-start))" >> "$out/passed.tsv"
start=$SECONDS
"${wan[@]}" iperf3 -s -D -I "$out/iperf.pid"
server=$(<"$out/iperf.pid")
for proto in tcp udp; do
    args=()
    if [[ $proto == udp ]]; then args=(-u -b 10M); fi
    "${lan[@]}" iperf3 -c 198.18.0.1 -t 5 "${args[@]}" -J > "$out/$proto.json"
    jq -e '(.error|not) and (.end.sum_received.bits_per_second>0 or .end.sum.bits_per_second>0)' "$out/$proto.json" >/dev/null
    printf '%s throughput\t%s\n' "$proto" "$((SECONDS-start))" >> "$out/passed.tsv"
    start=$SECONDS
done
touch "$out/network-complete"
