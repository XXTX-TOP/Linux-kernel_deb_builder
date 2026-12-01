#!/usr/bin/env bash
# Match both native Alpine uploads, their jobs and their signed DEB source before signing.
set -euo pipefail
run=$1
[[ $run =~ ^[1-9][0-9]*$ ]]
api="repos/$GITHUB_REPOSITORY"
mkdir -p input/signed
cd input
gh api "$api/actions/runs/$run" > run.json
repo_id=$(gh api "$api" --jq .id)
workflow=$(gh api "$api/actions/workflows/ecosystems.yml" --jq .id)
sha=$(jq -er --argjson run "$run" --argjson repo "$repo_id" --argjson wf "$workflow" --arg branch "$GITHUB_REF_NAME" '
    select(.id==$run and .repository.id==$repo and .head_repository.id==$repo and .workflow_id==$wf and
    .path==".github/workflows/ecosystems.yml" and .head_branch==$branch and .event=="workflow_dispatch" and
    .status=="completed" and .conclusion=="success") | .head_sha | select(test("^[a-f0-9]{40}$"))' run.json)
git merge-base --is-ancestor "$sha" HEAD
gh api --paginate --slurp "$api/actions/runs/$run/artifacts?per_page=100" > artifacts.json
gh api --paginate --slurp "$api/actions/runs/$run/jobs?filter=latest&per_page=100" > jobs.json
for arch in amd64 arm64; do
    job=$(jq -cer --arg arch "$arch" --arg sha "$sha" '[.[].jobs[]|select(.name==("validate ("+$arch+", alpine)") and
        .head_sha==$sha and .conclusion=="success")]|select(length==1)|.[0]' jobs.json)
    asset=$(jq -cer --arg arch "$arch" --arg sha "$sha" --argjson job "$job" --argjson repo "$repo_id" --argjson run "$run" '
        [.[].artifacts[]|select(.name==("kernel-alpine-"+$arch+"-generic") and .expired==false and
        .workflow_run.id==$run and .workflow_run.repository_id==$repo and .workflow_run.head_repository_id==$repo and
        .workflow_run.head_sha==$sha and .created_at[0:19]>=$job.started_at[0:19] and .created_at[0:19]<=$job.completed_at[0:19] and
        .size_in_bytes>0 and .size_in_bytes<=1073741824)]|select(length==1)|.[0]' artifacts.json)
    bash ../scripts/trusted-artifact.sh unzip "$(jq -er .id <<< "$asset")" "$(jq -er .digest <<< "$asset")" "$arch"
    jq -n --argjson asset "$asset" --argjson job "$job" --arg sha "$sha" '{artifact:$asset.id,digest:$asset.digest,job:$job.html_url,commit:$sha}' > "$arch-origin.json"
done
tag=$(jq -er .benchmark_input.ref amd64/input.json)
[[ $tag =~ ^kernel-v([0-9]+\.[0-9]+(\.[0-9]+)?)-r[1-9][0-9]*$ ]]
gh api "$api/releases/tags/$tag" | jq -e --arg tag "$tag" '.tag_name==$tag and .immutable and (.draft or .prerelease|not)' >/dev/null
python3 ../src/kernel_builder/published.py "$GITHUB_REPOSITORY" "$tag" signed SHA256SUMS SHA256SUMS.sig build-info-amd64.json build-info-arm64.json
gpg --batch --dearmor -o trusted.gpg ../keys/release.asc
gpgv --keyring "$PWD/trusted.gpg" signed/SHA256SUMS.sig signed/SHA256SUMS
for arch in amd64 arm64; do
    name="build-info-$arch.json"
    (cd signed && sha256sum "$name" | grep -Fx -f - SHA256SUMS)
    jq -e --arg tag "$tag" --arg repo "$GITHUB_REPOSITORY" --arg arch "$arch" --arg sum "sha256:$(sha256sum signed/SHA256SUMS|cut -d' ' -f1)" \
        --slurpfile signed "signed/$name" 'select(.benchmark_input.ref==$tag and .benchmark_input.repository==$repo and
        .benchmark_input.digest==$sum and .arch==$arch and .profile=="generic" and .qemu_boot_passed and .compatibility_passed) |
        del(.benchmark_input)==$signed[0]' "$arch/input.json" >/dev/null
done
echo "tag=alpine-${tag#kernel-}" >> "$GITHUB_OUTPUT"
