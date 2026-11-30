#!/usr/bin/env bash
# Exercise the freshly built image and headers in native, disposable containers.
set -euo pipefail
bundle=$(realpath "${1:?usage: bash scripts/compat-test.sh BUNDLE}")
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) echo "Unsupported runner: $arch" >&2; exit 2 ;; esac
script=$(realpath "$(dirname "$0")/compat-container.sh")
tools=$(mktemp -d)
trap 'rm -rf -- "$tools"' EXIT
if [[ -n ${XOLT_MODULE_LLVM:-} ]]; then
    # Supplied by the native qualification job after verifying the OCI digest and image identity.
    if [[ -e $bundle/toolchain-provenance.json || ! -x $XOLT_MODULE_LLVM/bin/clang ]]; then
        echo "Conflicting or missing external-module compiler" >&2
        exit 1
    fi
    llvm=$(realpath "$XOLT_MODULE_LLVM")
else
    llvm="$tools/llvm"
    bash "$(dirname "$script")/compat-toolchain.sh" "$bundle" "$llvm"
fi
mounts=()
if [[ -d $llvm ]]; then mounts+=(--mount "type=bind,src=$llvm,dst=/opt/xxtx-llvm,readonly"); fi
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
