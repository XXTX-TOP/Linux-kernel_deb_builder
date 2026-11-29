#!/usr/bin/env bash
# The hosted native runner creates source build inputs. The build container receives no credentials.
set -euo pipefail
phase=${1:?train or build}
repo=$(pwd -P); job="$RUNNER_TEMP/xolt"
mkdir -p "$job"/{inputs,work,prefix,profile}
plan=$(python3 scripts/xolt/source-plan.py "$COMPONENT" "$ARCH" "$OPTIMIZATION")
OPTIMIZATION=$(jq -r .optimization <<< "$plan"); export OPTIMIZATION
compiler=$(jq -r .compiler <<< "$plan")
mapfile -t sources < <(jq -r '.sources[]' <<< "$plan")
bash scripts/xolt/source-fetch.sh "$job/inputs" "${sources[@]}"
if [[ $phase == train || $OPTIMIZATION == *bolt* ]]; then
    mkdir -p "$job/inputs/kernel/linux"
    bash scripts/verified-source.sh "$VERSION" "$SOURCE" "$job/inputs/kernel"
fi
if [[ $phase == build && $COMPONENT == clang && $OPTIMIZATION == *pgo* ]]; then
    (cd "$job/profile" && sha256sum -c SHA256SUMS)
fi
docker buildx build --load --target builder -f scripts/xolt/source.Dockerfile \
    --build-arg "COMPILER=$compiler" -t xolt-source-builder .
docker run --rm --init --network none --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e ARCH -e COMPONENT -e OPTIMIZATION \
    --mount "type=bind,src=$repo,dst=/repo,readonly" --mount "type=bind,src=$job/inputs,dst=/inputs,readonly" \
    --mount "type=bind,src=$job/work,dst=/work" --mount "type=bind,src=$job/profile,dst=/profile,readonly" \
    --mount "type=bind,src=$job/prefix,dst=/opt/xolt" xolt-source-builder bash /repo/scripts/xolt/source-build.sh "$phase" \
    2>&1 | tee "$job/toolchain-build.log"
if [[ $phase == train ]]; then
    cp "$job/work/evidence/"{profile.txt,kernel.profdata} "$job/profile/"
    jq -n --arg arch "$ARCH" --arg version "$VERSION" --arg commit "$GITHUB_SHA" --argjson run "$GITHUB_RUN_ID" \
        '{schema_version:1,arch:$arch,version:$version,source_commit:$commit,source_run_id:$run}' > "$job/profile/training-info.json"
    (cd "$job/profile" && sha256sum kernel.profdata profile.txt training-info.json > SHA256SUMS)
else
    cp "$repo/scripts/xolt/source-lock.json" "$job/work/evidence/"
    if [[ -s "$job/profile/kernel.profdata" ]]; then
        sha256sum "$job/profile/kernel.profdata" | cut -d' ' -f1 > "$job/work/evidence/llvm-profdata.sha256"
        if [[ -s "$job/profile/reuse.json" ]]; then cp "$job/profile/reuse.json" "$job/work/evidence/"; fi
    fi
    image="ghcr.io/${GITHUB_REPOSITORY,,}-xolt-$COMPONENT"
    tag="$image:candidate-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT-$ARCH"
    docker buildx build --load --target candidate -f scripts/xolt/source.Dockerfile --build-context "compiled=$job/prefix" \
        --build-arg "COMPILER=$compiler" --tag "$tag" --label "org.opencontainers.image.source=https://github.com/$GITHUB_REPOSITORY" \
        --label "org.opencontainers.image.revision=$GITHUB_SHA" --label "dev.xxtx.xolt.variant=$COMPONENT/$OPTIMIZATION/$ARCH" .
    docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
        -e HOME=/tmp --mount "type=bind,src=$repo,dst=/repo,readonly" "$tag" \
        bash /repo/scripts/xolt/source-selftest.sh "$COMPONENT" "$OPTIMIZATION" "$ARCH" | tee "$job/work/evidence/selftest.txt"
    docker push "$tag"
    digest=$(docker buildx imagetools inspect "$tag" | awk '$1=="Digest:" {print $2}')
    [[ $digest =~ ^sha256:[0-9a-f]{64}$ ]]
    printf 'image=%s@%s\n' "$image" "$digest" >> "$GITHUB_OUTPUT"
fi
