#!/usr/bin/env bash
set -euo pipefail

# Functions share the native build context declared by main. Each invocation has its own work tree.
collect_diagnostics() {
    local work=$1 diagnostics=$2 repo=$3 file stage control sub
    local -a paths=()
    mkdir -p "$diagnostics" || return
    for file in "$work"/{*.deb,*.buildinfo,*.changes,upstream.fingerprint,boot.log,incremental.json} "$work"/bundle/* "$work/out/.config"; do
        if [[ -f "$file" ]]; then cp -- "$file" "$diagnostics/"; fi
    done
    if [[ -s "$work/ccache.stats" ]]; then
        python3 "$repo/scripts/kbuild-observe.py" cache "$work/ccache.stats" > "$diagnostics/ccache.json"
        CCACHE_STATSLOG="$work/ccache.stats" ccache --show-log-stats > "$diagnostics/ccache.txt"
    fi
    stage="$work/out/debian"
    for control in "$stage"/linux-*/DEBIAN/control; do
        if [[ -f "$control" ]]; then
            sub=${control#"$stage"/}
            paths+=("debian/${sub%%/*}")
        fi
    done
    if (( ${#paths[@]} )); then
        tar -C "$work/out" --zstd -cf "$diagnostics/package-staging.tar.zst" -- "${paths[@]}"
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
        collect_diagnostics "$work" "$repo/diagnostics/build-${work##*.}" "$repo"
    fi
    rm -rf -- "$work"
    exit "$status"
}

verify_source() {
    local upstream normalized
    mkdir "$work/linux" || return
    bash "$repo/scripts/verified-source.sh" "$version" "$source" "$work" || return
    cd "$work/linux" || return
    upstream=$(make -s kernelversion) || return
    # A final x.y release has SUBLEVEL=0 in its Makefile.
    normalized=$(sed -E 's/^([0-9]+\.[0-9]+)\.0(-rc[0-9]+)?$/\1\2/' <<< "$upstream")
    if [[ "$upstream" != "$version" && "$normalized" != "$version" ]]; then
        echo "Source reports Linux $upstream, expected $version" >&2
        return 1
    fi
    if [[ -n "${GITHUB_OUTPUT:-}" ]]; then printf 'verified_source=true\n' >> "$GITHUB_OUTPUT"; fi
}

build_options() {
    case "$compiler" in
        gcc) unset LLVM ;;
        clang) export LLVM=1 ;;
        *) echo "[E1001] Expected gcc or clang" >&2; return 2 ;;
    esac
    case "${CCACHE_MAXSIZE:-2G}" in 1G|2G|3G) ;; *) echo '[E1001] CCACHE_MAXSIZE must be 1G, 2G or 3G' >&2; return 2 ;; esac
    case "${BUILD_JOBS:-auto}" in auto|4|5|6|8) ;; *) echo '[E1001] BUILD_JOBS must be auto, 4, 5, 6 or 8' >&2; return 2 ;; esac
    case "${KBUILD_INCREMENTAL_TEST:-false}" in true|false) ;; *) echo '[E1001] Invalid incremental option' >&2; return 2 ;; esac
    case "${USE_CCACHE:-false}" in true|false) ;; *) echo '[E1001] Invalid compiler cache option' >&2; return 2 ;; esac
    case "${DEB_COMPRESSION:-compact}" in
        fast)       KDEB_COMPRESS=zstd DPKG_DEB_COMPRESSOR_LEVEL=3 ;;
        balanced)   KDEB_COMPRESS=zstd DPKG_DEB_COMPRESSOR_LEVEL=6 ;;
        compatible) KDEB_COMPRESS=xz DPKG_DEB_COMPRESSOR_LEVEL=3 ;;
        compact)    KDEB_COMPRESS=xz DPKG_DEB_COMPRESSOR_LEVEL=6 ;;
        *) echo '[E1001] Unknown Debian compression profile' >&2; return 2 ;;
    esac
    export KDEB_COMPRESS DPKG_DEB_COMPRESSOR_TYPE="$KDEB_COMPRESS" DPKG_DEB_COMPRESSOR_LEVEL
}

configure() {
    export KBUILD_OUTPUT="$work/out" KERNEL_CC="$compiler"
    export MAKEFILES="$repo/packaging/portable-host-tools.mk"
    mkdir "$KBUILD_OUTPUT"
    if [[ "${USE_CCACHE:-false}" == true ]]; then
        export KERNEL_CC="ccache $compiler" CCACHE_BASEDIR="$work" CCACHE_COMPILERCHECK=content
        export CCACHE_COMPRESS=1 CCACHE_COMPRESSLEVEL=1 CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-2G}"
        export CCACHE_STATSLOG="$work/ccache.stats"
        touch "$CCACHE_STATSLOG"
        ccache --get-config compiler_check
    fi
    bash "$repo/scripts/configure-kernel.sh" "$arch" "$profile" "${CONFIG_PATH:-}"
}

job_count() {
    local cores=$1 memory_kib=$2 requested=$3 max_jobs
    # Leave a GiB for the OS; one compiler process has a budget of at least 768 MiB.
    max_jobs=$(( (memory_kib - 1048576) / 786432 ))
    ((max_jobs >= 1)) || max_jobs=1
    if [[ "$requested" == auto ]]; then requested=$cores; fi
    ((requested <= cores * 2)) || requested=$((cores * 2))
    ((requested <= max_jobs)) || requested=$max_jobs
    printf '%s\n' "$requested"
}

compile() {
    local started mem_kib revision memory_limit memory_used container_kib
    local -a kbuild
    export KBUILD_BUILD_USER=xxtx KBUILD_BUILD_HOST=kernel-builder
    SOURCE_DATE_EPOCH=$(stat -c %Y Makefile)
    KBUILD_BUILD_TIMESTAMP=$(date -u -d "@$SOURCE_DATE_EPOCH" -R)
    revision=${GITHUB_RUN_NUMBER:-1}
    [[ "$revision" =~ ^[1-9][0-9]*$ ]]
    KDEB_PKGVERSION="${version/-rc/~rc}-$revision"
    export SOURCE_DATE_EPOCH KBUILD_BUILD_TIMESTAMP KDEB_PKGVERSION KBUILD_BUILD_VERSION="$revision"
    mem_kib=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
    if [[ -r /sys/fs/cgroup/memory.max && -r /sys/fs/cgroup/memory.current ]]; then
        memory_limit=$(</sys/fs/cgroup/memory.max)
        memory_used=$(</sys/fs/cgroup/memory.current)
        if [[ "$memory_limit" =~ ^[0-9]+$ && "$memory_used" =~ ^[0-9]+$ ]]; then
            container_kib=$(( (memory_limit - memory_used) / 1024 ))
            ((mem_kib <= container_kib)) || mem_kib=$container_kib
        fi
    fi
    jobs=$(job_count "$(nproc)" "$mem_kib" "${BUILD_JOBS:-auto}")
    export DPKG_DEB_THREADS_MAX="$jobs"
    kbuild=(make --no-print-directory -C "$work/linux" "O=$KBUILD_OUTPUT" "CC=$KERNEL_CC" "KBUILD_BUILD_VERSION=$revision")
    if [[ "$arch" == amd64 ]]; then kbuild+=(ARCH=x86_64); else kbuild+=(ARCH=arm64); fi
    release=$(bash "$repo/scripts/configured-release.sh" "$KBUILD_OUTPUT" "$arch" "${kbuild[@]}")
    kbuild+=("KERNELRELEASE=$release" "-j$jobs")
    printf 'Building Linux %s for %s using %s, %s jobs, %s level %s\n' \
        "$version" "$arch" "$KERNEL_CC" "$jobs" "$KDEB_COMPRESS" "$DPKG_DEB_COMPRESSOR_LEVEL"
    df -h .
    started=$SECONDS
    "${kbuild[@]}" headers all
    elapsed=$((SECONDS-started))
    if [[ "${KBUILD_INCREMENTAL_TEST:-false}" == true ]]; then
        python3 "$repo/scripts/kbuild-observe.py" repeat "$KBUILD_OUTPUT" "$work/incremental.json" "${kbuild[@]}" headers all
    fi
    started=$SECONDS
    PATH="$repo/packaging/source-date-bin:$PATH" "${kbuild[@]}" bindeb-pkg
    package_seconds=$((SECONDS-started))
    [[ "$release" == "$(<"$KBUILD_OUTPUT/include/config/kernel.release")" ]]
}

bundle_packages() {
    local output parent commit signer tool_version package members suffix cache_record=null
    local -a packages=(*.deb)
    if (( ${#packages[@]} == 0 )); then echo "No Debian packages produced" >&2; return 1; fi
    suffix=$KDEB_COMPRESS
    if [[ "$suffix" == zstd ]]; then suffix=zst; fi
    for package in "${packages[@]}"; do
        members=$(ar t "$package")
        grep -Fxq "data.tar.$suffix" <<< "$members" || { echo "Unexpected DEB compression: $package" >&2; return 1; }
    done
    mkdir bundle
    mv -- "${packages[@]}" bundle/
    cp upstream-source.json bundle/
    cp "$KBUILD_OUTPUT/.config" bundle/kernel.config
    cp "$KBUILD_OUTPUT/config-features.tsv" bundle/
    if [[ -n ${XOLT_PROVENANCE:-} ]]; then cp "$XOLT_PROVENANCE" bundle/toolchain-provenance.json; fi
    if [[ -f incremental.json ]]; then cp incremental.json bundle/; fi
    if [[ "${USE_CCACHE:-false}" == true ]]; then
        ccache --show-log-stats > bundle/ccache.txt
        python3 "$repo/scripts/kbuild-observe.py" cache "$CCACHE_STATSLOG" > bundle/ccache.json
        jq -e '.cacheable_calls > 0' bundle/ccache.json >/dev/null || { echo 'No target compilations reached ccache' >&2; return 1; }
        cache_record=$(jq -c 'del(.counters)' bundle/ccache.json)
    fi
    if [[ -f boot.log ]]; then cp boot.log bundle/; fi
    commit=$(git -C "$repo" rev-parse HEAD)
    signer=$(<upstream.fingerprint)
    tool_version=$("$compiler" --version | sed -n '1p')
    jq -n --arg arch "$arch" --arg version "$version" --arg release "$release" \
        --arg deb_version "$KDEB_PKGVERSION" --arg commit "$commit" --arg source "$source" \
        --arg image "${KERNEL_TOOLCHAIN_IMAGE:-}" --arg signer "$signer" --arg compiler "$tool_version" --arg profile "$profile" \
        --arg distribution "${DISTRIBUTION:-upstream}" --arg hardware "${HARDWARE:-generic}" \
        --argjson seconds "$elapsed" --argjson packing "$package_seconds" --argjson jobs "$jobs" --argjson boot_test "${BOOT_TEST:-0}" \
        --arg compression "${DEB_COMPRESSION:-compact}" --arg algorithm "$KDEB_COMPRESS" --argjson level "$DPKG_DEB_COMPRESSOR_LEVEL" \
        --argjson ccache "$cache_record" --arg cc "$KERNEL_CC" \
        '{arch:$arch,version:$version,kernelrelease:$release,deb_version:$deb_version,commit:$commit,
          source:$source,profile:$profile,distribution:$distribution,hardware:$hardware,compile_seconds:$seconds,parallel_jobs:$jobs,
          cc_command:$cc,ccache:$ccache,package_seconds:$packing,compression:{profile:$compression,algorithm:$algorithm,level:$level},
          toolchain_image:(if $image=="" then null else $image end),upstream_signer:$signer,compiler:$compiler,qemu_boot_passed:($boot_test==1)}' > bundle/build-info.json
    (cd bundle && sha256sum -- * > SHA256SUMS)
    parent="$repo/artifact/$version/$arch/$profile"
    if [[ ${DISTRIBUTION:-upstream} != upstream || ${HARDWARE:-generic} != generic ]]; then
        parent="$parent/${DISTRIBUTION:-upstream}-${HARDWARE:-generic}"
    fi
    mkdir -p "$parent"
    output="$parent/build-${work##*.}"
    if [[ ${KBUILD_REPRODUCIBLE_PATH:-false} == true ]]; then
        # Keep sequential reproducibility runs in the same checkout independent.
        output=$(mktemp -d "$parent/build-XXXXXXXX")
    fi
    mv -T bundle "$output"
    printf 'Packages: %s\n' "$output"
    if [[ -n "${GITHUB_OUTPUT:-}" ]]; then printf 'directory=%s\n' "$output" >> "$GITHUB_OUTPUT"; fi
}

main() (
    local repo arch version source row free_kib work phase
    local profile=${PROFILE:-generic} compiler=${COMPILER:-gcc} release elapsed package_seconds jobs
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
    build_options
    # This entry point builds natively. Ignore a caller's Debian-style ARCH during source verification.
    unset ARCH KBUILD_OUTPUT
    free_kib=$(df -Pk "$repo" | awk 'END {print $4}')
    if (( free_kib < 8*1024*1024 )); then echo "Less than 8 GiB available for compilation" >&2; exit 1; fi
    case ${KBUILD_REPRODUCIBLE_PATH:-false} in
        true)
            # Embedded assembler paths and host-tool debug information include
            # this directory. Reproducibility runners mount the checkout at /src.
            work="$repo/.kernel-build.replica"
            mkdir -m 700 -- "$work" || { echo "Cannot reserve $work for this build" >&2; exit 1; }
            ;;
        false) work=$(mktemp -d "$repo/.kernel-build.XXXXXXXX") ;;
        *) echo '[E1001] Invalid reproducible path option' >&2; exit 2 ;;
    esac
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
    python3 "$repo/scripts/check-header-abi.py" "linux-headers-${release}_${KDEB_PKGVERSION}_${arch}.deb"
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
