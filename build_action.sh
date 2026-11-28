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

free_kib=$(df -Pk "$repo" | awk 'END {print $4}')
if (( free_kib < 8*1024*1024 )); then
    echo "Less than 8 GiB available on the build filesystem" >&2
    exit 1
fi
work=$(mktemp -d "$repo/.kernel-build.XXXXXXXX")
cleanup() {
    status=$?
    if (( status != 0 )); then
        diagnostics="$repo/diagnostics/build-${work##*.}"
        mkdir -p "$diagnostics"
        for file in "$work"/{*.deb,*.buildinfo,*.changes,upstream.fingerprint,boot.log} "$work"/bundle/* "$work/linux/.config"; do
            if [[ -f "$file" ]]; then cp "$file" "$diagnostics/"; fi
        done
        stage="$work/linux/debian"
        if [[ -d "$stage" ]]; then
            paths=()
            for control in "$stage"/linux-*/DEBIAN/control; do
                if [[ -f "$control" ]]; then
                    sub=${control#"$stage"/}
                    paths+=("debian/${sub%%/*}")
                fi
            done
            if (( ${#paths[@]} )); then
                tar -C "$work/linux" --zstd -cf "$diagnostics/package-staging.tar.zst" -- "${paths[@]}"
            fi
        fi
        (cd "$diagnostics" && find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > "$work/diagnostics.sha256")
        cp "$work/diagnostics.sha256" "$diagnostics/SHA256SUMS"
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
profile=${PROFILE:-generic}
compiler=${COMPILER:-gcc}
case "$compiler" in
    gcc) tool=gcc ;;
    clang) export LLVM=1; tool=clang ;;
    *) echo "Expected gcc or clang" >&2; exit 2 ;;
esac
if [[ "${USE_CCACHE:-false}" == true ]]; then
    export PATH="/usr/lib/ccache:$PATH" CCACHE_BASEDIR="$PWD"
    ccache --max-size "${CCACHE_MAXSIZE:-1G}"
    ccache --zero-stats
fi
bash "$repo/scripts/configure-kernel.sh" "$arch" "$profile" "${CONFIG_PATH:-}"
printf 'Building Linux %s for %s\n' "$version" "$arch"
export DPKG_DEB_COMPRESSOR_TYPE=xz
export KBUILD_BUILD_USER=xxtx KBUILD_BUILD_HOST=kernel-builder
SOURCE_DATE_EPOCH=$(stat -c %Y Makefile)
KBUILD_BUILD_TIMESTAMP=$(date -u -d "@$SOURCE_DATE_EPOCH" -R)
export SOURCE_DATE_EPOCH KBUILD_BUILD_TIMESTAMP
revision=${GITHUB_RUN_NUMBER:-1}
export KDEB_PKGVERSION="${version/-rc/~rc}-$revision"
cores=$(nproc)
memory_jobs=$(awk '/^MemAvailable:/ {print int($2/786432)}' /proc/meminfo)
jobs=$((memory_jobs < cores ? memory_jobs : cores))
(( jobs > 0 )) || jobs=1
df -h .
started=$SECONDS
make -j"$jobs" bindeb-pkg
elapsed=$((SECONDS-started))

# Kbuild finalizes this value when it synchronizes the merged configuration.
release=$(<include/config/kernel.release)

cd "$work"
shopt -s nullglob
packages=(*.deb)
if [[ "${DEFER_VALIDATION:-false}" != true ]]; then
    bash "$repo/scripts/check-packages.sh" "$work" "$release" "$arch" "$KDEB_PKGVERSION"
fi
if [[ "${BOOT_TEST:-0}" == 1 ]]; then
    images=(linux-image-"${release}"_*.deb)
    bash "$repo/scripts/boot-test.sh" "${images[0]}" "$release" "$work/boot.log"
fi
mkdir bundle
mv -- "${packages[@]}" bundle/
cp linux/.config bundle/kernel.config
cp linux/config-features.tsv bundle/
if [[ "${USE_CCACHE:-false}" == true ]]; then ccache -s > bundle/ccache.txt; fi
if [[ -f boot.log ]]; then cp boot.log bundle/; fi
jq -n --arg arch "$arch" --arg version "$version" --arg release "$release" \
    --arg deb_version "$KDEB_PKGVERSION" --arg commit "$(git -C "$repo" rev-parse HEAD)" \
    --arg source "$source" --arg signer "$(<upstream.fingerprint)" --arg compiler "$($tool --version | sed -n '1p')" --arg profile "$profile" \
    --argjson seconds "$elapsed" --argjson jobs "$jobs" \
    --argjson boot_test "${BOOT_TEST:-0}" \
    '{arch:$arch,version:$version,kernelrelease:$release,deb_version:$deb_version,commit:$commit,
      source:$source,profile:$profile,compile_seconds:$seconds,parallel_jobs:$jobs,upstream_signer:$signer,compiler:$compiler,qemu_boot_passed:($boot_test==1)}' > bundle/build-info.json
(cd bundle && sha256sum -- * > SHA256SUMS)
parent="$repo/artifact/$version/$arch/$profile"
mkdir -p "$parent"
output="$parent/build-${work##*.}"
mv -T bundle "$output"
printf 'Packages: %s\n' "$output"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
    printf 'directory=%s\n' "$output" >> "$GITHUB_OUTPUT"
fi
