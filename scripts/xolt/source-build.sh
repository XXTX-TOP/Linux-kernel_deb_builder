#!/usr/bin/env bash
# Run inside the native xolt builder, as the runner user, with verified inputs and network disabled.
set -euo pipefail
phase=${1:?train or build}
component=${COMPONENT:?} opt=${OPTIMIZATION:?} arch=${ARCH:?}
[[ $(dpkg --print-architecture) == "$arch" ]]
prefix=/opt/xolt
src=/inputs
work=/work
jobs=$(nproc); ((jobs <= 4)) || jobs=4
export CMAKE_BUILD_PARALLEL_LEVEL="$jobs"
case $arch in
    amd64) targets=(X86); karch=x86_64 ;;
    # arm64 defconfig builds a 32-bit compatibility vDSO with the Thumb backend.
    arm64) targets=(AArch64 ARM); karch=arm64 ;;
    *) exit 2 ;;
esac
mkdir -p "$work/build" "$work/evidence"
dpkg-query -W -f='${binary:Package}\t${Version}\n' > "$work/evidence/debian-packages.tsv"
cd "$work/build"
binutils() {
    mkdir binutils && cd binutils
    "$src/binutils/configure" --prefix="$prefix" --disable-gdb --disable-gprofng --disable-sim \
        --disable-werror --disable-nls --enable-plugins --enable-deterministic-archives
    make "-j$jobs"
    make install-strip
    cd ..
}
llvm() {
    local folder=$1
    shift
    python3 "$src/tc-build/build-llvm.py" --build-stage1-only --no-ccache --no-assertions \
        --llvm-folder "$src/llvm" --build-folder "$work/build/llvm" --install-folder "$folder" \
        --distribution-profile kernel --projects clang lld --targets "${targets[@]}" \
        --install-targets distribution --vendor-string XXTX "$@"
}
if [[ $phase == train && $component == clang ]]; then
    llvm "$work/instrumented" --build-targets distribution -D LLVM_BUILD_INSTRUMENTED=IR \
        "LLVM_PARALLEL_COMPILE_JOBS=$jobs" LLVM_PARALLEL_LINK_JOBS=1
    mkdir "$work/profiles" "$work/linux-objects"
    export XOLT_PROFILE_DIR="$work/profiles" XOLT_INSTRUMENTED_CLANG="$work/instrumented/bin/clang"
    kbuild=(make --no-print-directory -C "$src/kernel/linux" "O=$work/linux-objects" "ARCH=$karch"
            LLVM=1 CC=/repo/scripts/xolt/training-cc.sh)
    timeout 10m "${kbuild[@]}" defconfig
    timeout 30m "${kbuild[@]}" "-j$jobs" init/main.o kernel/sched/core.o mm/memory.o
    for unit in main core memory; do
        compgen -G "$work/profiles/$unit-*.profraw" >/dev/null
    done
    llvm-profdata merge "$work/profiles/"*.profraw -o "$work/evidence/kernel.profdata"
    llvm-profdata show "$work/evidence/kernel.profdata" > "$work/evidence/profile.txt"
    grep -Eq 'Total functions: [1-9][0-9]*' "$work/evidence/profile.txt"
    exit 0
fi
[[ $phase == build ]]
case $component in
    gcc|binutils)
        binutils
        if [[ $component == gcc ]]; then
            mkdir gcc && cd gcc
            config=(--prefix="$prefix" '--enable-languages=c,c++' --disable-multilib --disable-nls --disable-libsanitizer
                    "--with-as=$prefix/bin/as" "--with-ld=$prefix/bin/ld")
            goal=all
            case "$opt" in
                standard) config+=(--disable-bootstrap) ;;
                lto) config+=(--with-build-config=bootstrap-lto-lean); goal=bootstrap-lean ;;
                pgo) goal=profiledbootstrap ;;
                pgo-lto) config+=(--with-build-config=bootstrap-lto-lean); goal=profiledbootstrap ;;
                *) exit 2 ;;
            esac
            "$src/gcc/configure" "${config[@]}"
            make "-j$jobs" "$goal"
            make install-strip
            "$prefix/bin/gcc" -O2 "$src/gcc/gcc/testsuite/gcc.c-torture/execute/arith-rand.c" -o "$work/arith-rand"
            "$work/arith-rand"
        else
            printf '%s\n' '#!/bin/sh' 'exec /usr/bin/gcc -B/opt/xolt/bin/ "$@"' > "$prefix/bin/gcc"
            chmod 755 "$prefix/bin/gcc"
        fi ;;
    clang)
        build_targets=(distribution)
        args=()
        defs=("LLVM_PARALLEL_COMPILE_JOBS=$jobs" LLVM_PARALLEL_LINK_JOBS=1)
        if [[ $opt == *pgo* ]]; then
            test -s /profile/kernel.profdata
            defs+=(LLVM_PROFDATA_FILE=/profile/kernel.profdata)
        fi
        if [[ $opt == *lto* ]]; then args+=(--lto thin); fi
        if [[ $opt == *bolt* ]]; then
            args+=(--projects clang lld bolt)
            defs+=("CMAKE_EXE_LINKER_FLAGS=-Wl,--emit-relocs" LLVM_TOOL_LLVM_DRIVER_BUILD=OFF BOLT_ENABLE_RUNTIME=ON)
            # LLVM creates perf2bolt as a symlink when linking llvm-bolt.
            build_targets+=(llvm-bolt merge-fdata)
        fi
        llvm "$prefix" "${args[@]}" --build-targets "${build_targets[@]}" -D "${defs[@]}"
        if [[ $opt == *bolt* ]]; then
            bash /repo/scripts/xolt/bolt-kernel.sh "$work" "$prefix" "$src/kernel/linux" "$karch"
            readelf -SW "$(readlink -f "$prefix/bin/clang")" | grep -F '.note.bolt_info' > "$work/evidence/bolt.txt"
        fi ;;
    *) exit 2 ;;
esac
mkdir -p "$prefix/share/xolt"
cp /repo/scripts/xolt/source-lock.json "$work/evidence/debian-packages.tsv" "$prefix/share/xolt/"
printf '%s\n' "$component/$opt/$arch" > "$prefix/share/xolt/variant"
