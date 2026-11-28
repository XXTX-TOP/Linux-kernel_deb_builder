#!/usr/bin/env bash
# Materialize one previously tested architecture from its signed public release.
set -euo pipefail
tag=$1 arch=$2 out=$3
[[ "$tag" =~ ^kernel-v[0-9]+\.[0-9]+(\.[0-9]+)?-r[0-9]+$ && "$arch" =~ ^(amd64|arm64)$ ]]
repo=$(cd "$(dirname "$0")/.." && pwd)
dir=$(mktemp -d)
trap 'rm -rf -- "$dir"' EXIT
mkdir -p "$out"
out=$(realpath "$out")
gh release download "$tag" --dir "$dir" --pattern SHA256SUMS --pattern SHA256SUMS.sig \
    --pattern "linux-image-*_${arch}.deb" --pattern "linux-headers-*_${arch}.deb" \
    --pattern "build-info-$arch.json" --pattern "kernel-$arch.config" --pattern "features-$arch.tsv"
gpg --dearmor --output "$dir/key.gpg" "$repo/keys/release.asc"
cd "$dir"
gpgv --keyring "$dir/key.gpg" SHA256SUMS.sig SHA256SUMS
for file in *.deb "build-info-$arch.json" "kernel-$arch.config" "features-$arch.tsv"; do
    digest=$(sha256sum -- "$file")
    grep -Fxq -- "$digest" SHA256SUMS
done
mv -- *.deb "$out/"
cp "build-info-$arch.json" "$out/build-info.json"
cp "kernel-$arch.config" "$out/kernel.config"
cp "features-$arch.tsv" "$out/config-features.tsv"
printf '%s\n' "$tag" > "$out/reused-from.txt"
(cd "$out" && sha256sum -- * > SHA256SUMS)
