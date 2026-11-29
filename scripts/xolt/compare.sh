#!/usr/bin/env bash
# Paired native experiments on one runner; both legs build and boot fresh packages.
set -euo pipefail
experiment=$1 version=$2 source=$3 order=$4
case $experiment in
    gcc) pair=(gcc-13 gcc-14) ;;
    clang) pair=(clang-18 clang-19) ;;
    upstream) pair=(clang-18 kernel-clang) ;;
    linker) pair=(clang-bfd clang-lld) ;;
    assembler) pair=(clang-gnu-as clang-ias) ;;
    *) exit 2 ;;
esac
case "$order" in ab) ;; ba) pair=("${pair[1]}" "${pair[0]}") ;; *) exit 2 ;; esac
export USE_CCACHE=false BOOT_TEST=1 DEB_COMPRESSION=fast BUILD_JOBS=4 GITHUB_RUN_NUMBER=1
export SOURCE_CACHE=/tmp/xolt-source-cache TZ=UTC LC_ALL=C
repo=$PWD
for setting in "${pair[@]}"; do (
    dest="$repo/reports/$setting"
    mkdir -p "$dest/bin"
    export COMPILER=clang
    case $setting in
        gcc-*) COMPILER=gcc; ln -s "/usr/bin/$setting" "$dest/bin/gcc"; linker=/usr/bin/ld.bfd ;;
        kernel-clang) export PATH="/opt/kernel-llvm/bin:$PATH"; linker=/opt/kernel-llvm/bin/ld.lld ;;
        clang-19) export PATH="/usr/lib/llvm-19/bin:$PATH"; linker=/usr/lib/llvm-19/bin/ld.lld ;;
        *) export PATH="/usr/lib/llvm-18/bin:$PATH"; linker=/usr/lib/llvm-18/bin/ld.lld ;;
    esac
    if [[ $setting == clang-bfd ]]; then linker=/usr/bin/ld.bfd; fi
    export PATH="$dest/bin:$PATH" XOLT_LD="$linker" XOLT_LINK_LOG="$dest/links.jsonl"
    export MAKEFLAGS="LD=$repo/scripts/xolt/timed-ld"
    if [[ $setting == clang-gnu-as ]]; then MAKEFLAGS+=' LLVM_IAS=0'; fi
    "$COMPILER" --version > "$dest/compiler.txt"
    "$linker" --version > "$dest/linker.txt"
    lscpu --json > "$dest/cpu.json"
    if [[ $setting == kernel-clang ]]; then cp /opt/kernel-llvm/provenance.json "$dest/"; fi
    export GITHUB_OUTPUT="$dest/build-output"
    start=$SECONDS
    bash build_action.sh "$version" "$source"
    build=$(sed -n 's/^directory=//p' "$GITHUB_OUTPUT")
    [[ $build == "$repo/artifact/"* && -s "$build/boot.log" ]]
    cp "$build"/{build-info.json,kernel.config,boot.log,SHA256SUMS,config-features.tsv} "$dest/"
    jq -n --arg setting "$setting" --arg experiment "$experiment" --arg image "$XOLT_IMAGE" --arg order "$order" \
      --argjson wall "$((SECONDS-start))" '{setting:$setting,experiment:$experiment,image:$image,order:$order,total_seconds:$wall}' > "$dest/sample.json"
    rm -rf -- "$build" "${dest:?}/bin"
); done
python3 scripts/xolt/report.py reports
