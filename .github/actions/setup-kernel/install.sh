#!/usr/bin/env bash
# Install the same compiler and packaging dependencies on a native runner or OCI image.
set -euo pipefail
compiler=${1:?expected gcc or clang}
case $compiler in
    gcc) extra=() ;;
    clang) extra=(clang llvm lld) ;;
    *) echo "Unsupported compiler: $compiler" >&2; exit 2 ;;
esac
case $(dpkg --print-architecture) in
    amd64) triple=x86-64-linux-gnu ;;
    arm64) triple=aarch64-linux-gnu ;;
    *) echo 'Expected a native amd64 or arm64 environment' >&2; exit 2 ;;
esac
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
    bc bison build-essential ca-certificates ccache cpio curl debhelper dpkg-dev \
    fakeroot flex "gcc-$triple" git gnupg jq kmod libdw-dev libelf-dev libssl-dev \
    libxxhash-dev libzstd-dev lz4 openssl pkg-config python3 rsync xz-utils \
    zlib1g-dev zstd "${extra[@]}"
