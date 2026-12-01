#!/usr/bin/env bash
set -euo pipefail
stage=$1 out=$2
here=$(cd "$(dirname "$0")" && pwd)
base=$(<"$here/../ecosystems/fedora-bootc-image")
rel=$(jq -er .kernelrelease "$stage/input.json")
mkdir "$stage/observer" "$stage/source"
install -m755 "$here/bootc-guest.sh" "$stage/observer/guest.sh"
cp "$here/bootc.service" "$stage/observer/"
printf '%s\n' "$rel" > "$stage/observer/release"
cat > "$stage/observer/Containerfile" <<'IMAGE'
ARG BASE
FROM ${BASE}
COPY guest.sh release /usr/share/kernel-trial/
COPY bootc.service /usr/lib/systemd/system/kernel-trial.service
RUN if ! command -v skopeo; then dnf -y install skopeo && dnf clean all; fi && systemctl enable kernel-trial.service
IMAGE
vendor=localhost/kernel-trial-vendor:v1
candidate=localhost/kernel-trial-project:v1
sudo podman build --build-arg "BASE=$base" -t "$vendor" "$stage/observer"
printf '*\n!root/\n!root/**\n' > "$stage/.containerignore"
sudo podman build --build-arg "BASE=$vendor" --build-arg "KERNELRELEASE=$rel" -t "$candidate" -f "$here/../ecosystems/Containerfile" "$stage"
sudo skopeo copy "containers-storage:$candidate" "oci:$stage/source/candidate"
truncate -s 5G "$out/source.ext4"
sudo mkfs.ext4 -q -F -L KERNELSOURCE -d "$stage/source" "$out/source.ext4"
# The installer can only receive this newly allocated regular file as its target.
truncate -s 16G "$out/system.raw"
sudo podman run --privileged --rm --pid=host --security-opt label=disable \
    -v /dev:/dev -v /var/lib/containers:/var/lib/containers -v "$out:/export" \
    "$vendor" bootc install to-disk --via-loopback --generic-image --filesystem ext4 \
    --karg console=ttyS0,115200 /export/system.raw
