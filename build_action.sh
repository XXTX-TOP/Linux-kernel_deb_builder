#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "$0")" && pwd)
if [[ $# -eq 0 ]]; then
    release=$(python3 "$repo/get-newest-version.py" stable)
    IFS=$'\t' read -r version source <<< "$release"
elif [[ $# -eq 2 ]]; then
    version=$1
    source=$2
else
    echo "Usage: $0 [VERSION SOURCE_URL]" >&2
    exit 2
fi

work=$(mktemp -d "$repo/.kernel-build.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/linux"
curl --fail --location --retry 3 --output "$work/archive" "$source"
tar -xf "$work/archive" -C "$work/linux" --strip-components=1
rm "$work/archive"

cd "$work/linux"
upstream=$(make -s kernelversion)
# Upstream tarballs for x.y have a zero SUBLEVEL in their Makefile.
normalized=$(sed -E 's/^([0-9]+\.[0-9]+)\.0(-rc[0-9]+)?$/\1\2/' <<< "$upstream")
if [[ "$upstream" != "$version" && "$normalized" != "$version" ]]; then
    echo "Downloaded source reports Linux $upstream, expected $version" >&2
    exit 1
fi
cp "$repo/config" .config
bash -e "$repo/config_setup.sh"
make olddefconfig
release=$(make -s kernelrelease)
printf 'Building Linux %s (%s)\n' "$version" "$release"
export DPKG_DEB_COMPRESSOR_TYPE=xz
make -j"$(nproc)" bindeb-pkg

cd "$work"
shopt -s nullglob
images=(linux-image-"${release}"_*.deb)
headers=(linux-headers-"${release}"_*.deb)
if (( ${#images[@]} != 1 || ${#headers[@]} != 1 )); then
    echo "Missing image or headers for $release" >&2
    exit 1
fi
packages=(*.deb)
for package in "${packages[@]}"; do
    dpkg-deb --info "$package" >/dev/null
done
mkdir -p "$repo/artifact/$version"
mv -- "${packages[@]}" "$repo/artifact/$version/"
