#!/usr/bin/env bash
set -euo pipefail
row=$(python3 get-newest-version.py exact --version "$VERSION")
IFS=$'\t' read -r version source <<< "$row"
[[ $version == "$VERSION" ]]
case "$ARCH" in amd64) qemu='qemu-system-x86' ;; arm64) qemu='qemu-system-arm' ;; *) exit 2 ;; esac
sudo apt-get update
sudo apt-get install -y --no-install-recommends "$qemu" cpio fakeroot
root=$PWD
mkdir -p "$RUNNER_TEMP/xolt-source"
lscpu --json > results/cpu.json
for run in "$FIRST" "$SECOND"; do
    origin="$root/results/source-$run/report.json"
    read -r image compiler < <(jq -er '[.image,.compiler]|@tsv' "$origin")
    dest="$root/results/measurement-$run"
    mkdir "$dest"
    docker run --rm --init --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$root:/src" -w /src \
        -v "$RUNNER_TEMP/xolt-source:/source" -e SOURCE_CACHE=/source -e USE_CCACHE=false -e PROFILE \
        -e KBUILD_REPRODUCIBLE_PATH=true -e GITHUB_RUN_NUMBER=1 -e TZ=UTC -e LC_ALL=C -e EXPECTED_ARCH="$ARCH" \
        -e BUILD_JOBS=4 -e DEB_COMPRESSION=fast -e COMPILER="$compiler" -e GITHUB_OUTPUT="/src/results/measurement-$run/output" \
        "$image" bash build_action.sh "$version" "$source"
    path=$(sed -n 's|^directory=/src/artifact/||p' "$dest/output")
    [[ $path == "$version/$ARCH/$PROFILE/build-"* && $path != *..* ]]
    dir="$root/artifact/$path"
    read -r release seconds < <(jq -er '[.kernelrelease,.compile_seconds]|@tsv' "$dir/build-info.json")
    deb=("$dir"/linux-image-*.deb)
    [[ ${#deb[@]} == 1 ]]
    bash scripts/boot-test.sh "${deb[0]}" "$release" "$dest/boot.log"
    cp "$dir"/{build-info.json,SHA256SUMS,kernel.config} "$dest/"
    jq -n --argjson seconds "$seconds" --argjson run "$run" --slurpfile source "$origin" --slurpfile build "$dest/build-info.json" \
        '{name:$source[0].optimization,status:"PASS",$seconds,detail:{source_run:$run,image:$source[0].image,
          compiler:$build[0].compiler,package_seconds:$build[0].package_seconds,kernelrelease:$build[0].kernelrelease,booted:true}}' >> results/cells.jsonl
    rm -rf -- "$dir"
done
jq -n --arg arch "$ARCH" --arg version "$VERSION" --arg profile "$PROFILE" --arg component "$COMPONENT" \
    --slurpfile tests results/cells.jsonl '{schema_version:1,suite:"XOLT source comparison",$arch,$version,$profile,compiler:$component,
    environment:"Same native runner, 4 jobs, cold compiler cache, fixed build path",$tests}' > results/report.json
