#!/usr/bin/env bash
# Run only inside the disposable Debian build container of cross-kernel.yml.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd -P)
arch=${TARGET_ARCH:?} hardware=${HARDWARE:?} version=${VERSION:?} source=${SOURCE:?}
python3 "$repo/scripts/cross-evidence.py" plan "$arch" "$hardware" >/dev/null
case "$arch" in
    riscv64) karch=riscv; triple=riscv64-linux-gnu ;;
    loong64) karch=loongarch; triple=loongarch64-linux-gnu ;;
    *) exit 2 ;;
esac
[[ $(dpkg --print-architecture) == amd64 && $("$triple-gcc" -dumpmachine) == "$triple" ]]
work=$(mktemp -d)
report="$repo/cross-report" packages="$repo/cross-packages"
mkdir -p "$report" "$packages" "$work/linux" "$work/out"
: > "$report/steps.tsv"
exec > >(tee "$report/cross-build.log") 2>&1
phase='upstream signature and version'; started=$SECONDS
finish() {
    local rc=$?; trap - EXIT
    if ((rc)); then printf '%s\tFAIL\t%d\n' "$phase" "$((SECONDS - started))" >> "$report/steps.tsv"; fi
    python3 "$repo/scripts/cross-evidence.py" report "$report" "$rc" || rc=1
    rm -rf -- "$work"
    exit "$rc"
}
trap finish EXIT
passed() {
    printf '%s\tPASS\t%d\n' "$phase" "$((SECONDS - started))" >> "$report/steps.tsv"
    phase=$1; started=$SECONDS
}
bash "$repo/scripts/verified-source.sh" "$version" "$source" "$work"
kbuild=(make --no-print-directory -C "$work/linux" "O=$work/out" "ARCH=$karch" "CROSS_COMPILE=$triple-")
actual=$("${kbuild[@]}" -s kernelversion)
normalized=$(sed -E 's/^([0-9]+\.[0-9]+)\.0(-rc[0-9]+)?$/\1\2/' <<< "$actual")
[[ $version == "$actual" || $version == "$normalized" ]]
cp "$work/upstream.fingerprint" "$report/"
passed 'effective Kconfig and hardware fragments'
fragments=("$repo/configs/architectures/$arch.config" "$repo/configs/cross/virt.config" "$repo/configs/cross/$arch.config")
if [[ $hardware != generic ]]; then fragments+=("$repo/configs/hardware/$hardware.config"); fi
cat "${fragments[@]}" > "$work/requested.config"
printf 'CONFIG_LOCALVERSION="-xxtx-%s-%s"\n' "$arch" "$hardware" >> "$work/requested.config"
"${kbuild[@]}" "KCONFIG_ALLCONFIG=$work/requested.config" alldefconfig
"${kbuild[@]}" olddefconfig
python3 "$repo/scripts/cross-evidence.py" config "$work/out/.config" "$work/requested.config"
cp "$work/out/.config" "$report/kernel.config"
release=$("${kbuild[@]}" -s kernelrelease)
[[ $release == *"-xxtx-$arch-$hardware" ]]
passed 'cross compilation and Debian packaging'
export KDEB_PKGVERSION="${version/-rc/~rc}-${GITHUB_RUN_NUMBER:?}" KDEB_COMPRESS=zstd KBUILD_DEBARCH="$arch"
export DPKG_DEB_COMPRESSOR_LEVEL=3 KDEB_CHANGELOG_DIST=unstable KBUILD_BUILD_USER=xxtx KBUILD_BUILD_HOST=cross-builder
jobs=$(nproc); ((jobs <= 4)) || jobs=4
# Target OpenSSL development packages are declared unconditionally by upstream. This small
# configuration does not build sign-file or BTF. The target compiler, static target libc,
# native build dependencies and every target ELF in the distributed packages are checked.
"${kbuild[@]}" "-j$jobs" "KERNELRELEASE=$release" DPKG_FLAGS=--no-check-builddeps bindeb-pkg
passed 'Debian control and target ELF identity'
bash "$repo/scripts/check-packages.sh" "$work" "$release" "$arch" "$KDEB_PKGVERSION"
image="$work/linux-image-${release}_${KDEB_PKGVERSION}_${arch}.deb"
headers="$work/linux-headers-${release}_${KDEB_PKGVERSION}_${arch}.deb"
python3 "$repo/scripts/cross-evidence.py" package "$image" "$arch" image
python3 "$repo/scripts/cross-evidence.py" package "$headers" "$arch" headers
passed 'boot packaged image on QEMU virt using target PID 1'
bash "$repo/scripts/boot-test.sh" "$image" "$release" "$report/boot.log"
cp "$image" "$headers" "$packages/"
cp "$report/"{kernel.config,boot.log,upstream.fingerprint} "$packages/"
jq -n --arg version "$version" --arg arch "$arch" --arg hardware "$hardware" --arg release "$release" \
    --arg commit "$GITHUB_SHA" --arg compiler "$("$triple-gcc" --version | sed -n '1p')" --arg source "$source" \
    '{version:$version,arch:$arch,hardware:$hardware,kernelrelease:$release,commit:$commit,compiler:$compiler,source:$source,
      build_arch:"amd64",cross_compiled:true,qemu_boot_passed:true,physical_hardware_tested:false}' > "$packages/cross-info.json"
(cd "$packages" && sha256sum -- * > SHA256SUMS)
passed complete
