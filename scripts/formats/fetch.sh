#!/usr/bin/env bash
# Fetch only complete, successful multi-format runs produced by this repository.
set -euo pipefail
run=$1
[[ $run =~ ^[1-9][0-9]*$ ]]
api="repos/$GITHUB_REPOSITORY"
repo=$(gh api "$api")
workflow=$(gh api "$api/actions/workflows/formats.yml" --jq .id)
sha=$(gh api "$api/actions/runs/$run" | jq -er --argjson run "$run" --argjson workflow "$workflow" --argjson repo "$(jq -r .id <<< "$repo")" --arg branch "$(jq -r .default_branch <<< "$repo")" '
 select(.id==$run and .repository.id==$repo and .head_repository.id==$repo and .head_branch==$branch and
 .status=="completed" and .conclusion=="success" and .event=="workflow_dispatch" and .workflow_id==$workflow and .path==".github/workflows/formats.yml")|
 .head_sha|select(test("^[a-f0-9]{40}$"))')
git merge-base --is-ancestor "$sha" HEAD
gh api --paginate --slurp "$api/actions/runs/$run/artifacts?per_page=100" > artifacts.json
fetch_artifact() {
    local name=$1 dest=$2 max_size=$3 id digest
    read -r id digest < <(jq -er --argjson run "$run" --arg sha "$sha" --arg name "$name" --argjson max_size "$max_size" '
        [.[]|.artifacts[]|select(.name==$name and .workflow_run.id==$run and .workflow_run.head_sha==$sha and
        (.expired|not) and .size_in_bytes>0 and .size_in_bytes<=$max_size)]|select(length==1)|.[0]|[.id,.digest]|@tsv' artifacts.json)
    bash scripts/trusted-artifact.sh unzip "$id" "$digest" "$dest"
}
for arch in amd64 arm64; do
    fetch_artifact "kernel-formats-$arch" "$arch" 2147483648
    python3 scripts/formats/validate.py "$arch" "$arch"
done
jq -e --slurpfile other arm64/input.json '.version==$other[0].version and .profile=="generic" and $other[0].profile=="generic"' amd64/input.json > /dev/null

# Verify each native installation reached the end of its module and removal checks.
targets=$(jq -er '[to_entries[] | .key as $distro | .value | to_entries[] | [$distro,.key,.value]] |
    select(map(.[1]) | unique == ["amd64","arm64"]) | .[] | @tsv' scripts/formats/rpm-targets.json)
mkdir installation-reports
while IFS=$'\t' read -r -u 3 distro arch image; do
    report="installation-reports/$distro-$arch"
    fetch_artifact "lab-report-rpm-$distro-$arch" "$report" 16777216
    python3 scripts/formats/validate.py --install "$report" "$arch" "$distro" "$image" "$arch/input.json"
done 3<<< "$targets"
