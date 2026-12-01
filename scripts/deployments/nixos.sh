#!/usr/bin/env bash
set -euo pipefail
stage=$1
out=$2
here=$(cd "$(dirname "$0")" && pwd)
nixpkgs=2ced669bc364aaadc953d5891c0d3edb6f521a00
mkdir "$stage/nixpkgs"
curl --fail --location --retry 3 "https://codeload.github.com/NixOS/nixpkgs/tar.gz/$nixpkgs" |
    tar -xz --strip-components=1 -C "$stage/nixpkgs"
cp "$here"/nixos{.nix,-guest.sh} "$here/../ecosystems/default.nix" "$stage/"
base=nixos/nix:2.30.3@sha256:d378876de1dca0534fc9fd3c03b1c6adf28447b87b65cb352060871570ace15b
docker run --rm --device /dev/kvm -v "$stage:/trial" -v "$out:/export" \
    -e NIX_PATH=nixpkgs=/trial/nixpkgs -e NIX_CONFIG=$'sandbox = false\nbuild-users-group =\nsystem-features = nixos-test kvm big-parallel' \
    "$base" sh -ec 'path=$(nix-build --no-out-link /trial/nixos.nix); cp "$path"/*.qcow2 /export/system.qcow2'
