#!/usr/bin/env bash
set -euo pipefail

repo=$(cd "$(dirname "$0")" && pwd)
arch=$(dpkg --print-architecture)
if [[ "$arch" != "${EXPECTED_ARCH:-$arch}" ]]; then
    echo "Runner architecture $arch does not match job target $EXPECTED_ARCH" >&2
    exit 1
fi
case "$arch" in
    amd64|arm64) ;;
    *) echo "Unsupported native architecture: $arch" >&2; exit 2 ;;
esac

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
case "$arch" in
    amd64) cp "$repo/config" .config ;;
    arm64)
        make defconfig
        scripts/kconfig/merge_config.sh -m .config "$repo/config-x/arm64/desktop.config"
        ;;
esac
bash "$repo/config_setup.sh"
make olddefconfig
printf 'Building Linux %s for %s\n' "$version" "$arch"
export DPKG_DEB_COMPRESSOR_TYPE=xz
make -j"$(nproc)" bindeb-pkg

# Kbuild finalizes this value when it synchronizes the merged configuration.
release=$(<include/config/kernel.release)

cd "$work"
shopt -s nullglob
images=(linux-image-"${release}"_*.deb)
headers=(linux-headers-"${release}"_*.deb)
if (( ${#images[@]} != 1 || ${#headers[@]} != 1 )); then
    echo "Missing image or headers for $release" >&2
    exit 1
fi
if [[ $(dpkg-deb -f "${images[0]}" Package) != "linux-image-$release" ||
      $(dpkg-deb -f "${headers[0]}" Package) != "linux-headers-$release" ]]; then
    echo "Package metadata does not match kernel release $release" >&2
    exit 1
fi
packages=(*.deb)
for package in "${packages[@]}"; do
    actual=$(dpkg-deb -f "$package" Architecture)
    if [[ "$actual" != "$arch" ]]; then
        echo "$package has Architecture: $actual (expected $arch)" >&2
        exit 1
    fi
done
# Publish the verified set together. Local rebuilds get separate directories.
mkdir bundle
mv -- "${packages[@]}" bundle/
cp linux/.config bundle/kernel.config
(cd bundle && sha256sum -- *.deb kernel.config > SHA256SUMS)
parent="$repo/artifact/$version/$arch"
mkdir -p "$parent"
output="$parent/build-${work##*.}"
mv -T bundle "$output"
printf 'Packages: %s\n' "$output"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    printf 'directory=%s\n' "$output" >> "$GITHUB_OUTPUT"
fi
