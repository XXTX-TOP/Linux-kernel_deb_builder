#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
case ${1:?select openwrt or a cross architecture} in
    openwrt)
        packages=(build-essential clang flex bison g++ gawk gcc-multilib g++-multilib gettext git libncurses-dev
                  libssl-dev python3-setuptools python3-pyelftools python3-venv rsync unzip zlib1g-dev file
                  wget libelf-dev swig xsltproc zstd time perl-modules-5.38 ca-certificates curl gnupg jq)
        ;;
    riscv64|loong64|cross)
        packages=(bc bison build-essential ca-certificates cpio curl debhelper dpkg-dev fakeroot flex git
                  gnupg jq kmod libdw-dev libelf-dev libssl-dev lz4 openssl pkg-config python3 rsync xz-utils zstd)
        if [[ $1 != loong64 ]]; then packages+=(gcc-riscv64-linux-gnu libc6-dev-riscv64-cross qemu-system-riscv opensbi); fi
        if [[ $1 != riscv64 ]]; then packages+=(gcc-loongarch64-linux-gnu libc6-dev-loong64-cross qemu-system-misc qemu-efi-loongarch64); fi
        ;;
    *) exit 2 ;;
esac
apt-get -o Acquire::Retries=3 update
apt-get -o Acquire::Retries=3 install -y --no-install-recommends "${packages[@]}"
