#!/usr/bin/env bash
# Validate local image labels, script identity, native architecture and usable compiler.
set -euo pipefail
image=${1:?expected pinned image} compiler=$2 repo=$3
arch=$(dpkg --print-architecture)
action=$(cd "$(dirname "$0")" && pwd)
hash=$(sha256sum "$action/install.sh" | cut -d' ' -f1)
[[ $(docker image inspect --format '{{.Architecture}}' "$image") == "$arch" ]]
[[ $(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.source"}}' "$image") == "https://github.com/$repo" ]]
[[ $(docker image inspect --format '{{index .Config.Labels "dev.xxtx.kernel.compiler"}}' "$image") == "$compiler" ]]
[[ $(docker image inspect --format '{{index .Config.Labels "dev.xxtx.kernel.dependencies"}}' "$image") == "$hash" ]]
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" -e HOME=/tmp "$image" bash -euc '
    [[ $(dpkg --print-architecture) == "$1" ]]
    getent passwd "$(id -u)" >/dev/null
    printf "int main(void) { return 0; }\n" | "$2" -Werror -x c - -o /tmp/native
    /tmp/native
    fakeroot sh -ec "touch /tmp/owner; chown 0:0 /tmp/owner; test \$(stat -c %u /tmp/owner) = 0"
    "$2" --version | head -1
' bash "$arch" "$compiler"
