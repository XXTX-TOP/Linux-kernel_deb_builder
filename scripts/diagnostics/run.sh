#!/usr/bin/env bash
set -euo pipefail
repo=$PWD
mode=$1
case "$mode" in kasan-ubsan|kcsan-lockdep|gcov|kcov|static) ;; *) exit 2 ;; esac
src="$repo/lab-source/linux"
out="$repo/lab-output"
tree="$RUNNER_TEMP/diagnostic-$mode"
mkdir -p "$out" "$tree" "$RUNNER_TEMP/uml-exec"
export TMPDIR="$RUNNER_TEMP/uml-exec"
cd "$src"
if [[ $mode == static ]]; then
    make ARCH=x86_64 O="$tree" defconfig
    make ARCH=x86_64 O="$tree" -j4 prepare
    # Trace normal source review of a fixed subsystem. Keep raw checker messages as evidence.
    pinned=5189e3fb018b783a26dcb45c02c114c1d1aad290
    git init -q "$RUNNER_TEMP/smatch"
    git -C "$RUNNER_TEMP/smatch" fetch --depth 1 https://repo.or.cz/smatch.git "$pinned"
    git -C "$RUNNER_TEMP/smatch" checkout -q --detach FETCH_HEAD
    [[ $(git -C "$RUNNER_TEMP/smatch" rev-parse HEAD) == "$pinned" ]]
    make -C "$RUNNER_TEMP/smatch" -j4
    for tool in "$RUNNER_TEMP/smatch/sparse" "$RUNNER_TEMP/smatch/smatch"; do
        [[ $(scripts/checker-valid.sh "$tool") == 1 ]]
        make ARCH=x86_64 O="$tree" C=2 CHECK="$tool" lib/string_helpers.o 2>&1 | tee "$out/${tool##*/}.log"
        grep -E 'CHECK[[:space:]]+lib/string_helpers.c' "$out/${tool##*/}.log"
    done
    printf '%s\n' "$pinned" > "$out/smatch-commit"
else
    arch=um
    options=()
    fragment="$repo/scripts/diagnostics/$mode.config"
    case "$mode" in
      kasan-ubsan|kcsan-lockdep) arch=x86_64 ;;
      gcov)
          fragment="$src/tools/testing/kunit/configs/coverage_uml.config"
          # The upstream UML coverage guide documents missing GCC counter files.
          options=(--make_options LLVM=1)
          export LLVM_PROFILE_FILE="$out/counters-%p.profraw"
          ;;
    esac
    python3 tools/testing/kunit/kunit.py run "${options[@]}" --arch "$arch" --jobs 4 --timeout 360 \
        --kunitconfig "$repo/scripts/lab/kunit.config" --kunitconfig "$fragment" \
        --build_dir "$tree" --json="$out/kunit.json" 2>&1 | tee "$out/kunit.log"
    grep -Fqx 'CONFIG_KUNIT=y' "$tree/.config"
    while read -r option; do
        [[ $option != CONFIG_*=y ]] || grep -Fxq "$option" "$tree/.config"
    done < "$fragment"
    cp "$tree/test.log" "$out/guest.log"
    if [[ $mode == gcov ]]; then
        shopt -s nullglob
        counters=("$out"/counters-*.profraw)
        (( ${#counters[@]} > 0 ))
        llvm-profdata merge -sparse "${counters[@]}" -o "$out/coverage.profdata"
        llvm-cov export --format=lcov "$tree/vmlinux" -instr-profile "$out/coverage.profdata" > "$out/coverage.info"
        grep -q '^DA:[0-9]*,[1-9]' "$out/coverage.info"
        lcov --summary "$out/coverage.info" | tee "$out/coverage-summary.txt"
    fi
fi
cp "$tree/.config" "$out/kernel.config"
