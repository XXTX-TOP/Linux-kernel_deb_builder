#!/usr/bin/env bash
# Validate precisely the newly published digest. No fallback to the runner's compiler.
set -euo pipefail
repo=$(pwd -P); job="$RUNNER_TEMP/xolt-kernel"; mkdir -p "$job/tmp" "$job/evidence"
phase=identity
failed() {
    local status=$?
    if (( status )); then
        jq -n --arg name "$phase" --arg arch "$ARCH" --arg version "$VERSION" --arg compiler "$COMPILER" \
            --arg component "$COMPONENT" --arg opt "$OPTIMIZATION" --arg image "$IMAGE" --arg commit "$GITHUB_SHA" --arg source_commit "${SOURCE_COMMIT:-$GITHUB_SHA}" \
            '{schema_version:1,suite:"xolt-source",status:"FAIL",version:$version,profile:"generic",arch:$arch,compiler:$compiler,
              component:$component,optimization:$opt,image:$image,commit:$commit,source_commit:$source_commit,tests:[{name:$name,status:"FAIL"}]}' > "$job/evidence/report.json"
    fi
}
trap failed EXIT
repository=$(tr '[:upper:]' '[:lower:]' <<< "$GITHUB_REPOSITORY")
expected="ghcr.io/$repository-xolt-$COMPONENT@sha256:"
digest=${IMAGE#"$expected"}
[[ $IMAGE == "$expected"* && $digest =~ ^[0-9a-f]{64}$ ]]
docker pull "$IMAGE"
[[ $(docker image inspect "$IMAGE" --format '{{.Architecture}}') == "$ARCH" ]]
[[ $(docker image inspect "$IMAGE" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}') == "$SOURCE_COMMIT" ]]
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
    -e HOME=/tmp --mount "type=bind,src=$repo,dst=/repo,readonly" "$IMAGE" \
    bash /repo/scripts/xolt/source-selftest.sh "$COMPONENT" "$OPTIMIZATION" "$ARCH" > "$job/evidence/selftest.txt"
phase=full-native-kernel
touch "$job/output"
docker run --rm --init --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp \
    --mount "type=bind,src=$repo,dst=$repo" --mount "type=bind,src=$job,dst=/xolt-job" \
    --workdir "$repo" -e GITHUB_RUN_NUMBER -e COMPILER -e "EXPECTED_ARCH=$ARCH" -e PROFILE=generic -e USE_CCACHE=false \
    -e DEFER_VALIDATION=false -e DEB_COMPRESSION=fast -e GITHUB_OUTPUT=/xolt-job/output -e TMPDIR=/xolt-job/tmp \
    "$IMAGE" bash build_action.sh "$VERSION" "$SOURCE" 2>&1 | tee "$job/evidence/compile.log"
bundle=$(sed -n 's/^directory=//p' "$job/output")
[[ -d $bundle && $(realpath "$bundle") == "$repo/artifact/$VERSION/$ARCH/generic/"* ]]
phase=native-package-boot-and-install
export TEST_BOOT=true PROFILE=generic
if [[ $COMPONENT == clang ]]; then
    # The exact compiler that produced the headers is needed by both distribution clients.
    export XOLT_MODULE_LLVM="$job/module-llvm"
    mkdir -p "$XOLT_MODULE_LLVM"
    container=$(docker create "$IMAGE")
    docker cp "$container:/opt/xolt/." "$XOLT_MODULE_LLVM/"
    docker rm "$container" >/dev/null
    printf '%s\n' "$IMAGE" > "$job/evidence/module-compiler-image.txt"
fi
bash scripts/validate-kernel.sh "$bundle" 2>&1 | tee "$job/evidence/validate.log"
cp "$bundle"/{build-info.json,boot.log,compatibility.log,SHA256SUMS,kernel.config} "$job/evidence/"
jq -e --arg version "$VERSION" --arg arch "$ARCH" --arg commit "$GITHUB_SHA" \
    '.version==$version and .arch==$arch and .profile=="generic" and .tested_commit==$commit and .qemu_boot_passed and .compatibility_passed' \
    "$bundle/build-info.json" >/dev/null
gzip "$job/evidence/compile.log"
jq -n --arg version "$VERSION" --arg arch "$ARCH" --arg compiler "$COMPILER" --arg component "$COMPONENT" \
    --arg optimization "$OPTIMIZATION" --arg image "$IMAGE" --arg commit "$GITHUB_SHA" --arg source_commit "$SOURCE_COMMIT" --slurpfile info "$bundle/build-info.json" \
    '{schema_version:1,suite:"xolt-source",status:"PASS",version:$version,profile:"generic",arch:$arch,compiler:$compiler,component:$component,
      optimization:$optimization,image:$image,commit:$commit,source_commit:$source_commit,tests:[{name:"candidate-compiler-selftest",status:"PASS"},
        {name:"full-native-kernel",status:"PASS",seconds:$info[0].compile_seconds},
        {name:"Debian-packaging",status:"PASS",seconds:$info[0].package_seconds},
        {name:"packaged-kernel-QEMU-boot",status:"PASS",detail:$info[0].kernelrelease},
        {name:"Debian-and-Ubuntu-package-lifecycle",status:"PASS"}]}' > "$job/evidence/report.json"
