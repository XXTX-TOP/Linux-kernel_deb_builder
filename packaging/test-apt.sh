#!/usr/bin/env bash
# Verify the signed flat repository with APT's own index and dependency resolver.
set -euo pipefail
assets=$(realpath "$1")
version=$2
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
topic="$scratch/kernel.list"
printf 'deb [signed-by=%s/xxtx-linux-kernel.gpg] file:%s ./\n' "$assets" "$assets" > "$topic"
for arch in amd64 arm64; do
    mkdir -p "$scratch/$arch/lists/partial" "$scratch/$arch/archives/partial"
    touch "$scratch/status"
    opts=(-o "APT::Architecture=$arch" -o "APT::Architectures=$arch" -o "Dir::Etc::sourcelist=$topic"
          -o Dir::Etc::sourceparts=- -o "Dir::State::lists=$scratch/$arch/lists"
          -o "Dir::State::status=$scratch/status" -o "Dir::Cache::archives=$scratch/$arch/archives"
          -o "Dir::Cache::pkgcache=" -o "Dir::Cache::srcpkgcache=" -o APT::Update::Error-Mode=any)
    apt-get "${opts[@]}" update
    # Kernel image packages also depend on host distribution packages (e.g. kmod).
    # Verify the repository supplies both exact dependencies of the metapackage.
    depends=$(apt-cache "${opts[@]}" show "linux-xxtxtop-desktop:$arch=$version" | sed -n 's/^Depends: //p')
    apt-cache "${opts[@]}" show "xkernel=$version" | grep -Fx "Architecture: all"
    for prefix in linux-image linux-headers; do
        name=$(grep -oE "$prefix-[^ ,()]+" <<< "$depends")
        pkg_version=$(sed -nE "s/.*$name \(= ([^)]+)\).*/\1/p" <<< "$depends")
        apt-cache "${opts[@]}" show "$name:$arch=$pkg_version" | grep -Fx "Architecture: $arch"
    done
done
