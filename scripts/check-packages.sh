#!/usr/bin/env bash
set -euo pipefail
dir=$1 release=$2 arch=$3 version=$4
shopt -s nullglob
packages=("$dir"/*.deb)
images=0 headers=0
for package in "${packages[@]}"; do
    [[ $(dpkg-deb -f "$package" Architecture) == "$arch" && $(dpkg-deb -f "$package" Version) == "$version" ]] ||
        { echo "Invalid version or architecture in $package" >&2; exit 1; }
    case "$(dpkg-deb -f "$package" Package)" in
        "linux-image-$release") images=$((images+1)) ;;
        "linux-headers-$release") headers=$((headers+1)) ;;
        linux-libc-dev) ;;
        *) echo "Unexpected package $package" >&2; exit 1 ;;
    esac
done
if (( images != 1 || headers != 1 )); then
    echo "Expected one image and one headers package for $release ($arch), found $images and $headers" >&2
    exit 1
fi
