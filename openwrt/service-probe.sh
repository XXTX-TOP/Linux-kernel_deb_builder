#!/usr/bin/env bash
# Connect a job service to the isolated guest WAN without publishing a host port.
set -euo pipefail
container=$1 console=$2 report=$3
[[ $container =~ ^[a-f0-9]{12,64}$ ]]
pid=$(docker inspect -f '{{.State.Pid}}' "$container")
[[ $pid =~ ^[1-9][0-9]*$ ]]
nonce=$(openssl rand -hex 24)
printf '%s\n' "$nonce" | docker exec -i "$container" sh -ec 'cat > /usr/share/nginx/html/probe.txt'
sudo ip link add wsvclink type veth peer name wsvcwan
trap 'sudo ip link del wsvclink || true' EXIT
sudo ip link set wsvclink master wbr-wan
sudo ip link set wsvclink up
sudo ip link set wsvcwan netns "$pid"
sudo nsenter -t "$pid" -n ip link set wsvcwan up
sudo nsenter -t "$pid" -n ip addr add 198.18.0.250/24 dev wsvcwan
started=$SECONDS
actual=$(sudo ip netns exec wrt-lan curl --noproxy '*' --retry 3 --max-time 10 -fsS http://198.18.0.250/probe.txt)
[[ $actual == "$nonce" ]]
here=$(cd "$(dirname "$0")" && pwd)
python3 "$here/network-console.py" "$console" 'uclient-fetch -qO - http://198.18.0.250/probe.txt' > "$report/service-response.txt"
grep -Fxq "$nonce" "$report/service-response.txt"
printf 'HTTP job service from guest and routed LAN\t%s\n' "$((SECONDS-started))" >> "$report/passed.tsv"
docker inspect --format '{{.Image}}' "$container" > "$report/service-image.txt"
bash "$here/service-protocols.sh" "$container" "$console" "$report" "$4"
