#!/usr/bin/env bash
# Exercise the freshly built image and headers in native, disposable containers.
set -euo pipefail
bundle=$(realpath "${1:?usage: bash scripts/compat-test.sh BUNDLE}")
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) echo "Unsupported runner: $arch" >&2; exit 2 ;; esac
script=$(realpath "$(dirname "$0")/compat-container.sh")
tools=$(mktemp -d)
trap 'rm -rf -- "$tools"' EXIT
bash "$(dirname "$script")/compat-toolchain.sh" "$bundle" "$tools/llvm"
mounts=()
if [[ -d $tools/llvm ]]; then mounts+=(--mount "type=bind,src=$tools/llvm,dst=/opt/xxtx-llvm,readonly"); fi
for distribution in debian:trixie-slim ubuntu:24.04; do
    docker pull --platform "linux/$arch" "$distribution"
    image_id=$(docker image inspect --format '{{.Id}}' "$distribution")
    echo "Testing $distribution ($image_id) on $arch"
    docker run --rm --platform "linux/$arch" \
        "${mounts[@]}" --mount "type=bind,src=$bundle,dst=/packages,readonly" \
        --mount "type=bind,src=$script,dst=/compat.sh,readonly" \
        --mount "type=bind,src=/etc/ssl/certs/ca-certificates.crt,dst=/vendor-ca.crt,readonly" \
        "$image_id" bash /compat.sh "$arch"
done
