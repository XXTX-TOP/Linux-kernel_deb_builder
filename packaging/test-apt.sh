#!/usr/bin/env bash
# Check the signed delivery on a native runner, then exercise the real APT solver.
set -euo pipefail
assets=$(realpath "${1:?usage: test-apt.sh SIGNED_ASSETS META_VERSION}")
version=${2:?missing Debian metapackage version}
source_uri=${3:-file:/srv/xxtx}
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) echo "Unsupported native architecture: $arch" >&2; exit 2 ;; esac
dpkg --validate-version "$version"
packaging=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
key="$scratch/project.gpg"
gpg --batch --output "$key" --dearmor "$packaging/../keys/release.asc"
chmod 644 "$key"
gpgv --keyring "$key" "$assets/InRelease"
gpgv --keyring "$key" "$assets/SHA256SUMS.sig" "$assets/SHA256SUMS"
info="build-info-$arch.json"
for record in InRelease "$info"; do
    hash=$(cd "$assets" && sha256sum -- "$record")
    grep -Fxq "$hash" "$assets/SHA256SUMS"
done
jq -e --arg arch "$arch" --arg version "${version%-*}" \
    '.arch==$arch and .version==$version' "$assets/$info" >/dev/null
release=$(jq -er '.kernelrelease | select(test("^[0-9][a-z0-9.+_-]+$"))' "$assets/$info")
compiled=$(jq -er .deb_version "$assets/$info")
dpkg --validate-version "$compiled"

mapfile -t distributions < "$packaging/../scripts/lab/distributions.txt"
for distro in "${distributions[@]}"; do
    docker pull --platform "linux/$arch" "$distro"
    image=$(docker image inspect --format '{{.Id}}' "$distro")
    printf 'APT installation: %s on %s (%s)\n' "$distro" "$arch" "$image"
    docker run --rm --platform "linux/$arch" \
        --mount "type=bind,src=$assets,dst=/srv/xxtx,readonly" \
        --mount "type=bind,src=$key,dst=/etc/apt/keyrings/xxtx.gpg,readonly" \
        --mount "type=bind,src=$packaging/test-apt-container.sh,dst=/test-apt.sh,readonly" \
        "$image" bash /test-apt.sh "$arch" "$version" "$release" "$compiled" "$source_uri"
done
