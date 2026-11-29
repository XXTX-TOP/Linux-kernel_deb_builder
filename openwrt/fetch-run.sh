#!/usr/bin/env bash
set -euo pipefail
run=$1
[[ $run =~ ^[1-9][0-9]*$ ]]
api="repos/$GITHUB_REPOSITORY"
repo=$(gh api "$api")
workflow=$(gh api "$api/actions/workflows/openwrt-build.yml" --jq .id)
meta=$(gh api "$api/actions/runs/$run")
sha=$(jq -er --arg branch "$(jq -r .default_branch <<< "$repo")" --argjson repo "$(jq -r .id <<< "$repo")" --argjson workflow "$workflow" --argjson run "$run" '
 select(.id==$run and .workflow_id==$workflow and .path==".github/workflows/openwrt-build.yml" and
 .repository.id==$repo and .head_repository.id==$repo and .head_branch==$branch and
 .event=="workflow_dispatch" and .status=="completed" and .conclusion=="success")|
 .head_sha|select(test("^[a-f0-9]{40}$"))' <<< "$meta")
git merge-base --is-ancestor "$sha" HEAD
for pair in openwrt-firmware:firmware lab-report-openwrt:lab; do
    name=${pair%:*}
    dest=${pair#*:}
    read -r id digest < <(gh api --paginate --slurp "$api/actions/runs/$run/artifacts?per_page=100" |
        jq -er --arg name "$name" --arg sha "$sha" --argjson id "$run" '
        [.[]|.artifacts[]|select(.name==$name and (.expired|not) and .workflow_run.id==$id and .workflow_run.head_sha==$sha
          and .size_in_bytes>0 and .size_in_bytes<=2147483648)]|select(length==1)|.[0]|[.id,.digest]|@tsv')
    bash scripts/trusted-artifact.sh unzip "$id" "$digest" "$dest"
done
# Verify the official manifest again before deriving any upgrade metadata.
gpg --batch --dearmor -o "$RUNNER_TEMP/openwrt.gpg" openwrt/keys/build.asc
gpgv --keyring "$RUNNER_TEMP/openwrt.gpg" --status-fd 1 firmware/upstream-sha256sums.asc firmware/upstream-sha256sums |
    grep -F '[GNUPG:] VALIDSIG 92C561DE55AE6552F3C736B82B0151090606D1D9 ' >/dev/null
for name in profiles.json feeds.buildinfo config.buildinfo version.buildinfo; do
    sum=$(sha256sum "firmware/upstream-$name")
    grep -Fxq "${sum%% *} *$name" firmware/upstream-sha256sums
done
if [[ ${2:-firmware} == sdk ]]; then
    python3 openwrt/sdk-feed.py prepare firmware lab feed "$run" "$sha" "$GITHUB_REPOSITORY"
    exit 0
fi
python3 openwrt/release.py firmware lab "$run" "$sha" "$GITHUB_REPOSITORY"
cp lab/report.json firmware/network-report.json
