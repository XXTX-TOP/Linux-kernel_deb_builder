#!/usr/bin/env bash
set -euo pipefail

# Functions share the native build context declared by main. Each invocation has its own work tree.
collect_diagnostics() {
    local work=$1 diagnostics=$2 file stage control sub
    local -a paths=()
    mkdir -p "$diagnostics" || return
    for file in "$work"/{*.deb,*.buildinfo,*.changes,upstream.fingerprint,boot.log} "$work"/bundle/* "$work/linux/.config"; do
        if [[ -f "$file" ]]; then cp -- "$file" "$diagnostics/"; fi
    done
    stage="$work/linux/debian"
    for control in "$stage"/linux-*/DEBIAN/control; do
        if [[ -f "$control" ]]; then
            sub=${control#"$stage"/}
            paths+=("debian/${sub%%/*}")
        fi
    done
    if (( ${#paths[@]} )); then
        tar -C "$work/linux" --zstd -cf "$diagnostics/package-staging.tar.zst" -- "${paths[@]}"
    fi
    (cd "$diagnostics" && find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 |
        sort -z | xargs -0 -r sha256sum > SHA256SUMS)
    printf 'Build diagnostics: %s\n' "$diagnostics" >&2
}

cleanup() {
    local status=$1 work=$2 repo=$3 phase=$4
    trap - EXIT
    set +e
    if (( status != 0 )); then
        printf '[%s] Build failed with exit status %s\n' "$phase" "$status" >&2
        collect_diagnostics "$work" "$repo/diagnostics/build-${work##*.}"
    fi
    rm -rf -- "$work"
    exit "$status"
}

verify_source() {
    local upstream normalized
    mkdir "$work/linux"
    bash "$repo/scripts/verified-source.sh" "$version" "$source" "$work"
    cd "$work/linux"
    upstream=$(make -s kernelversion)
    # A final x.y release has SUBLEVEL=0 in its Makefile.
    normalized=$(sed -E 's/^([0-9]+\.[0-9]+)\.0(-rc[0-9]+)?$/\1\2/' <<< "$upstream")
    if [[ "$upstream" != "$version" && "$normalized" != "$version" ]]; then
        echo "Source reports Linux $upstream, expected $version" >&2
        return 1
    fi
}

configure() {
    case "$compiler" in
        gcc) ;;
        clang) export LLVM=1 ;;
        *) echo "[E1001] Expected gcc or clang" >&2; return 2 ;;
    esac
    if [[ "${USE_CCACHE:-false}" == true ]]; then
        export PATH="/usr/lib/ccache:$PATH" CCACHE_BASEDIR="$PWD"
        ccache --max-size "${CCACHE_MAXSIZE:-1G}"
        ccache --zero-stats
    fi
    bash "$repo/scripts/configure-kernel.sh" "$arch" "$profile" "${CONFIG_PATH:-}"
}

compile() {
    local cores memory_jobs started
    export DPKG_DEB_COMPRESSOR_TYPE=xz KBUILD_BUILD_USER=xxtx KBUILD_BUILD_HOST=kernel-builder
    SOURCE_DATE_EPOCH=$(stat -c %Y Makefile)
    KBUILD_BUILD_TIMESTAMP=$(date -u -d "@$SOURCE_DATE_EPOCH" -R)
    KDEB_PKGVERSION="${version/-rc/~rc}-${GITHUB_RUN_NUMBER:-1}"
    export SOURCE_DATE_EPOCH KBUILD_BUILD_TIMESTAMP KDEB_PKGVERSION
    cores=$(nproc)
    memory_jobs=$(awk '/^MemAvailable:/ {print int($2/786432)}' /proc/meminfo)
    jobs=$((memory_jobs < cores ? memory_jobs : cores))
    (( jobs > 0 )) || jobs=1
    printf 'Building Linux %s for %s with %s jobs\n' "$version" "$arch" "$jobs"
    df -h .
    started=$SECONDS
    make -j"$jobs" bindeb-pkg
    elapsed=$((SECONDS-started))
    # Kbuild finalizes localversion during configuration synchronization.
    release=$(<include/config/kernel.release)
}

bundle_packages() {
    local output parent commit signer tool_version
    local -a packages=(*.deb)
    if (( ${#packages[@]} == 0 )); then echo "No Debian packages produced" >&2; return 1; fi
    mkdir bundle
    mv -- "${packages[@]}" bundle/
    cp linux/.config bundle/kernel.config
    cp linux/config-features.tsv bundle/
    if [[ "${USE_CCACHE:-false}" == true ]]; then ccache -s > bundle/ccache.txt; fi
    if [[ -f boot.log ]]; then cp boot.log bundle/; fi
    commit=$(git -C "$repo" rev-parse HEAD)
    signer=$(<upstream.fingerprint)
    tool_version=$("$compiler" --version | sed -n '1p')
    jq -n --arg arch "$arch" --arg version "$version" --arg release "$release" \
        --arg deb_version "$KDEB_PKGVERSION" --arg commit "$commit" --arg source "$source" \
        --arg signer "$signer" --arg compiler "$tool_version" --arg profile "$profile" \
        --argjson seconds "$elapsed" --argjson jobs "$jobs" --argjson boot_test "${BOOT_TEST:-0}" \
        '{arch:$arch,version:$version,kernelrelease:$release,deb_version:$deb_version,commit:$commit,
          source:$source,profile:$profile,compile_seconds:$seconds,parallel_jobs:$jobs,
          upstream_signer:$signer,compiler:$compiler,qemu_boot_passed:($boot_test==1)}' > bundle/build-info.json
    (cd bundle && sha256sum -- * > SHA256SUMS)
    parent="$repo/artifact/$version/$arch/$profile"
    mkdir -p "$parent"
    output="$parent/build-${work##*.}"
    mv -T bundle "$output"
    printf 'Packages: %s\n' "$output"
    if [[ -n "${GITHUB_OUTPUT:-}" ]]; then printf 'directory=%s\n' "$output" >> "$GITHUB_OUTPUT"; fi
}

main() (
    local repo arch version source row free_kib work phase
    local profile=${PROFILE:-generic} compiler=${COMPILER:-gcc} release elapsed jobs
    local -a images
    repo=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
    arch=$(dpkg --print-architecture)
    if [[ "$arch" != "${EXPECTED_ARCH:-$arch}" || ! "$arch" =~ ^(amd64|arm64)$ ]]; then
        echo "[E1001] Unsupported runner $arch for target ${EXPECTED_ARCH:-$arch}" >&2
        exit 2
    fi
    case $# in
        0) row=$(python3 "$repo/get-newest-version.py" stable); IFS=$'\t' read -r version source <<< "$row" ;;
        2) version=$1; source=$2 ;;
        *) echo "[E1001] Usage: $0 [VERSION SOURCE_URL]" >&2; exit 2 ;;
    esac
    free_kib=$(df -Pk "$repo" | awk 'END {print $4}')
    if (( free_kib < 8*1024*1024 )); then echo "Less than 8 GiB available for compilation" >&2; exit 1; fi
    work=$(mktemp -d "$repo/.kernel-build.XXXXXXXX")
    phase=E2002
    trap 'cleanup "$?" "$work" "$repo" "$phase"' EXIT
    shopt -s nullglob
    verify_source
    phase=E3001
    configure
    phase=E3002
    compile
    cd "$work"
    phase=E4001
    if [[ "${DEFER_VALIDATION:-false}" != true ]]; then
        bash "$repo/scripts/check-packages.sh" "$work" "$release" "$arch" "$KDEB_PKGVERSION"
    fi
    if [[ "${BOOT_TEST:-0}" == 1 ]]; then
        phase=E4002
        images=(linux-image-"${release}"_*.deb)
        bash "$repo/scripts/boot-test.sh" "${images[0]}" "$release" "$work/boot.log"
    fi
    phase=E4001
    bundle_packages
)

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi
