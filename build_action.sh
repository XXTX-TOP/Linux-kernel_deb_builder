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
cleanup() {
    status=$?
    if (( status != 0 )); then
        diagnostics="$repo/diagnostics/${work##*/}"
        mkdir -p "$diagnostics"
        for file in "$work"/{*.deb,*.buildinfo,*.changes,upstream.fingerprint,boot.log} "$work"/bundle/* "$work/linux/.config"; do
            if [[ -f "$file" ]]; then cp "$file" "$diagnostics/"; fi
        done
        echo "Build diagnostics: $diagnostics" >&2
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT
mkdir "$work/linux"
bash "$repo/scripts/verified-source.sh" "$version" "$source" "$work"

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
export KBUILD_BUILD_USER=xxtx KBUILD_BUILD_HOST=kernel-builder
export SOURCE_DATE_EPOCH=$(stat -c %Y Makefile)
export KBUILD_BUILD_TIMESTAMP=$(date -u -d "@$SOURCE_DATE_EPOCH" -R)
revision=${GITHUB_RUN_NUMBER:-1}
export KDEB_PKGVERSION="${version/-rc/~rc}-$revision"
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
    if [[ $(dpkg-deb -f "$package" Version) != "$KDEB_PKGVERSION" ]]; then
        echo "Unexpected Debian version in $package" >&2
        exit 1
    fi
    actual=$(dpkg-deb -f "$package" Architecture)
    if [[ "$actual" != "$arch" ]]; then
        echo "$package has Architecture: $actual (expected $arch)" >&2
        exit 1
    fi
done
# Publish the verified set together. Local rebuilds get separate directories.
if [[ "${BOOT_TEST:-0}" == 1 ]]; then
    bash "$repo/scripts/boot-test.sh" "$work/${images[0]}" "$release" "$work/linux" "$work/boot.log"
fi
mkdir bundle
mv -- "${packages[@]}" bundle/
cp linux/.config bundle/kernel.config
if [[ -f boot.log ]]; then cp boot.log bundle/; fi
jq -n --arg arch "$arch" --arg version "$version" --arg release "$release" \
    --arg deb_version "$KDEB_PKGVERSION" --arg commit "$(git -C "$repo" rev-parse HEAD)" \
    --arg source "$source" --arg signer "$(<upstream.fingerprint)" --arg compiler "$(gcc -dumpfullversion)" \
    --argjson boot_test "${BOOT_TEST:-0}" \
    '{arch:$arch,version:$version,kernelrelease:$release,deb_version:$deb_version,commit:$commit,
      source:$source,upstream_signer:$signer,compiler:$compiler,qemu_boot_passed:($boot_test==1)}' > bundle/build-info.json
(cd bundle && sha256sum -- * > SHA256SUMS)
parent="$repo/artifact/$version/$arch"
mkdir -p "$parent"
output="$parent/build-${work##*.}"
mv -T bundle "$output"
printf 'Packages: %s\n' "$output"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    printf 'directory=%s\n' "$output" >> "$GITHUB_OUTPUT"
fi
