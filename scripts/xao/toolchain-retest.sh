#!/usr/bin/env bash
# Native qualification of the exact producer manifest. The container gets only a separate build checkout.
set -euo pipefail
: "${VERSION:?}" "${ARCH:?}" "${COMPONENT:?}" "${FAMILY:?}" "${IMAGE:?}"
work="$RUNNER_TEMP/toolchain-retest"
evidence="$work/evidence"
mkdir -p "$evidence" "$work/checkout"
phase=image-identity
report() {
    local code=$? status=PASS
    if ((code)); then status=FAIL; fi
    jq -n --arg arch "$ARCH" --arg version "$VERSION" --arg compiler "$COMPONENT" --arg family "$FAMILY" \
        --arg run "$PRODUCER_RUN" --argjson attempt "$ATTEMPT" --arg source_commit "$SOURCE_COMMIT" \
        --argjson artifact "$RECORD_ID" --arg record_digest "$RECORD_DIGEST" --arg image "$IMAGE" \
        --arg commit "$GITHUB_SHA" --arg phase "$phase" --arg status "$status" \
        '{schema_version:1,suite:"toolchain-retest",$arch,$version,profile:"minimal",$compiler,$family,$image,
          producer_run:($run|tonumber),producer_attempt:$attempt,producer_commit:$source_commit,
          producer_artifact_id:$artifact,producer_artifact_digest:$record_digest,$commit,$status,
          tests:[{name:$phase,$status}]}' > "$evidence/report.json"
}
trap report EXIT
[[ $(dpkg --print-architecture) == "$ARCH" && $IMAGE =~ @sha256:[a-f0-9]{64}$ ]]
docker pull --platform "linux/$ARCH" "$IMAGE"
docker inspect --format '{{json .Architecture}}' "$IMAGE" | jq -e --arg a "$ARCH" '.==$a' >/dev/null
source_label=$(docker inspect --format '{{index .Config.Labels "org.opencontainers.image.source"}}' "$IMAGE")
revision_label=$(docker inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$IMAGE")
[[ $source_label == "https://github.com/$GITHUB_REPOSITORY" ]]
compiler=$COMPONENT
compiler_environment=()
if [[ $FAMILY == xolt ]]; then
    [[ $revision_label == "$(jq -er '.source_commit // .commit' "$work/producer/report.json")" ]]
    optimization=$(jq -er .optimization "$work/producer/report.json")
    docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp \
        --mount "type=bind,src=$PWD,dst=/repo,readonly" "$IMAGE" bash /repo/scripts/xolt/source-selftest.sh "$COMPONENT" "$optimization" "$ARCH"
    if [[ $COMPONENT == binutils ]]; then compiler=gcc; fi
elif [[ $FAMILY == upstream ]]; then
    [[ $COMPONENT == clang && $revision_label == "$SOURCE_COMMIT" ]]
    compiler_environment=(-e XOLT_PROVENANCE=/opt/kernel-llvm/provenance.json)
    config_id=$(docker image inspect "$IMAGE" --format '{{.Id}}')
    jq -e --arg arch "$ARCH" --arg id "$config_id" \
        '.suite=="XOLT compiler comparison" and .arch==$arch and .baseline=="upstream" and .environment.image==$id and
         ([.tests[]|select(.name=="kernel-clang" and .status=="PASS")]|length)==1' "$work/producer/report.json" >/dev/null
    docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
        "$IMAGE" cat /opt/kernel-llvm/provenance.json > "$evidence/compiler-origin.json"
    cmp "$evidence/compiler-origin.json" "$work/producer/kernel-clang/provenance.json"
    git show "$SOURCE_COMMIT:scripts/xolt/llvm-lock.json" | jq -e --arg arch "$ARCH" --slurpfile p "$evidence/compiler-origin.json" \
        '.[$p[0].version] as $lock | $p[0].host==$arch and $lock[$arch]==$p[0].sha256 and $lock.commit==$p[0].llvm_commit' >/dev/null
else
    [[ $FAMILY == standard && $revision_label == "$SOURCE_COMMIT" ]]
    [[ $(docker inspect --format '{{index .Config.Labels "dev.xxtx.kernel.compiler"}}' "$IMAGE") == "$COMPONENT" ]]
    # Use the official producer's dependency hash, even when the current install script has since advanced.
    expected=$(git show "$SOURCE_COMMIT:.github/actions/setup-kernel/install.sh" | sha256sum | cut -d' ' -f1)
    [[ $(docker inspect --format '{{index .Config.Labels "dev.xxtx.kernel.dependencies"}}' "$IMAGE") == "$expected" ]]
fi
phase=kernel-compile-and-packaging
git -C "$work/checkout" init --quiet
git -C "$work/checkout" fetch --quiet --depth=1 --no-tags "$PWD" "$GITHUB_SHA"
git -C "$work/checkout" checkout --quiet --detach FETCH_HEAD
selected=$(python3 get-newest-version.py exact --version "$VERSION")
IFS=$'\t' read -r resolved source <<< "$selected"
[[ $resolved == "$VERSION" ]]
docker run --rm --init --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp \
    --mount "type=bind,src=$work/checkout,dst=/src" --workdir=/src -e GITHUB_RUN_NUMBER -e EXPECTED_ARCH="$ARCH" \
    "${compiler_environment[@]}" -e COMPILER="$compiler" -e PROFILE=minimal -e USE_CCACHE=false -e DEB_COMPRESSION=fast -e GITHUB_OUTPUT=/src/build.output \
    "$IMAGE" bash build_action.sh "$VERSION" "$source" 2>&1 | tee "$evidence/compile.log"
bundle=$(sed -n 's|^directory=/src/artifact/||p' "$work/checkout/build.output")
[[ $bundle == "$VERSION/$ARCH/minimal/build-"* && $bundle != *..* ]]
bundle="$work/checkout/artifact/$bundle"
if [[ $FAMILY == upstream ]]; then
    cmp "$evidence/compiler-origin.json" "$bundle/toolchain-provenance.json"
fi
phase=packaged-kernel-boot-and-native-install
export TEST_BOOT=true PROFILE=minimal
bash scripts/validate-kernel.sh "$bundle" 2>&1 | tee "$evidence/validation.log"
jq -e --arg commit "$GITHUB_SHA" --arg version "$VERSION" --arg arch "$ARCH" \
    '.tested_commit==$commit and .arch==$arch and .version==$version and .profile=="minimal" and .qemu_boot_passed and .compatibility_passed' "$bundle/build-info.json" >/dev/null
cp "$bundle"/{build-info.json,boot.log,compatibility.log,kernel.config,SHA256SUMS} "$evidence/"
gzip "$evidence/compile.log"
phase=compile-package-boot-install
