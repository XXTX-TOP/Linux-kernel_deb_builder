#!/usr/bin/env bash
set -euo pipefail
: "${VERSION:?expected an exact Linux version}"
row=$(python3 get-newest-version.py exact --version "$VERSION")
IFS=$'\t' read -r version source <<< "$row"
[[ $version == "$VERSION" ]]
case "$ARCH" in amd64) qemu='qemu-system-x86' ;; arm64) qemu='qemu-system-arm' ;; *) exit 2 ;; esac
sudo apt-get update
sudo apt-get install -y --no-install-recommends "$qemu" cpio fakeroot
root=$PWD
mkdir -p "$RUNNER_TEMP/xolt-source"
lscpu --json > results/cpu.json
repeats=${REPETITIONS:-auto}
if [[ $repeats == auto ]]; then
    if [[ $PROFILE == minimal ]]; then repeats=2; else repeats=1; fi
fi
[[ $repeats =~ ^[123]$ ]]
measure() {
    local run=$1 pair=$2 position=$3 origin image compiler dest path dir release seconds config_digest
    local -a deb
    origin="$root/results/source-$run/report.json"
    read -r image compiler < <(jq -er '[.image,.compiler]|@tsv' "$origin")
    dest="$root/results/measurement-$run-$pair"
    mkdir "$dest"
    docker run --rm --init --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$root:/src" -w /src \
        -v "$RUNNER_TEMP/xolt-source:/source" -e SOURCE_CACHE=/source -e USE_CCACHE=false -e PROFILE \
        -e KBUILD_REPRODUCIBLE_PATH=true -e GITHUB_RUN_NUMBER=1 -e TZ=UTC -e LC_ALL=C -e EXPECTED_ARCH="$ARCH" \
        -e BUILD_JOBS=4 -e DEB_COMPRESSION=fast -e COMPILER="$compiler" -e GITHUB_OUTPUT="/src/results/measurement-$run-$pair/output" \
        "$image" bash build_action.sh "$version" "$source"
    path=$(sed -n 's|^directory=/src/artifact/||p' "$dest/output")
    [[ $path == "$version/$ARCH/$PROFILE/build-"* && $path != *..* ]]
    dir="$root/artifact/$path"
    read -r release seconds < <(jq -er '[.kernelrelease,.compile_seconds]|@tsv' "$dir/build-info.json")
    deb=("$dir"/linux-image-*.deb)
    [[ ${#deb[@]} == 1 ]]
    bash scripts/boot-test.sh "${deb[0]}" "$release" "$dest/boot.log"
    cp "$dir"/{build-info.json,SHA256SUMS,kernel.config} "$dest/"
    config_digest=$(sha256sum "$dest/kernel.config" | cut -d' ' -f1)
    jq -cn --argjson pair "$pair" --argjson position "$position" --arg config "$config_digest" --argjson seconds "$seconds" --argjson run "$run" --slurpfile source "$origin" --slurpfile build "$dest/build-info.json" \
        '{name:$source[0].optimization,status:"PASS",$seconds,detail:{source_run:$run,image:$source[0].image,
          pair:$pair,position:$position,config_sha256:$config,compiler:$build[0].compiler,package_seconds:$build[0].package_seconds,kernelrelease:$build[0].kernelrelease,booted:true}}' >> results/cells.jsonl
    rm -rf -- "$dir"
}
for ((pair=1; pair<=repeats; pair++)); do
    if (( pair % 2 )); then
        measure "$FIRST" "$pair" 1
        measure "$SECOND" "$pair" 2
    else
        measure "$SECOND" "$pair" 1
        measure "$FIRST" "$pair" 2
    fi
done
python3 scripts/xolt/pair-report.py results
