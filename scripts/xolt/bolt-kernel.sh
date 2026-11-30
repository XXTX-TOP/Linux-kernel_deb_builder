#!/usr/bin/env bash
# Instrument only three real kernel translation units on the native hosted runner.
set -euo pipefail
work=$1 prefix=$2 kernel=$3 arch=$4
build="$work/build/llvm/final"
tools="$work/bolt"
mkdir -p "$tools"/{bin,lib,profiles}
cp -L "$build/bin/llvm-bolt" "$build/bin/merge-fdata" "$tools/bin/"
runtime=$(find "$build" -type f -name libbolt_rt_instr.a -print -quit)
test -s "$runtime"
cp "$runtime" "$tools/lib/"
clang=$(readlink -f "$prefix/bin/clang")
test -x "$clang"
# The verified distribution is installed in a separate prefix. Reclaim CMake objects before profiling.
test "$build" = /work/build/llvm/final
rm -rf -- "$build"
bolt="$tools/bin/llvm-bolt"
"$bolt" --instrument --conservative-instrumentation --instrumentation-file="$tools/profiles/clang" \
    --instrumentation-file-append-pid -o "$tools/bin/clang.inst" "$clang"
export PATH="$prefix/bin:$PATH" XOLT_PROFILE_DIR="$tools/profiles" XOLT_INSTRUMENTED_CLANG="$tools/bin/clang.inst"
make_args=(-C "$kernel" "O=$tools/linux" "ARCH=$arch" LLVM=1 CC=/repo/scripts/xolt/training-cc.sh)
timeout 10m make "${make_args[@]}" defconfig
for unit in init/main kernel/sched/core mm/memory; do
    timeout 15m make "${make_args[@]}" -j1 "$unit.o"
    shopt -s nullglob
    records=("$tools/profiles/"*.fdata)
    (( ${#records[@]} > 0 ))
    "$tools/bin/merge-fdata" "${records[@]}" > "$tools/${unit##*/}.fdata"
    test -s "$tools/${unit##*/}.fdata"
    rm -- "${records[@]}"
done
"$tools/bin/merge-fdata" "$tools"/{main,core,memory}.fdata > "$tools/kernel.fdata"
sha256sum "$tools/kernel.fdata" > "$work/evidence/bolt-profile.sha256"
rm -- "$tools/bin/clang.inst"
"$bolt" --data="$tools/kernel.fdata" --reorder-blocks=ext-tsp --reorder-functions=cdsort \
    --split-functions --dyno-stats -o "$clang.bolt" "$clang"
mv "$clang.bolt" "$clang"
