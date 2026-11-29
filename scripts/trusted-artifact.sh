#!/usr/bin/env bash
# Shared origin and ZIP verification for recovery and benchmarking.
set -euo pipefail
api="repos/${GITHUB_REPOSITORY:?}"
scripts=$(cd "$(dirname "$0")" && pwd)
case "${1:-}" in
    run)
        run=$2
        [[ "$run" =~ ^[1-9][0-9]*$ ]]
        repo=$(gh api "$api")
        branch=$(jq -er .default_branch <<< "$repo")
        repo_id=$(jq -er .id <<< "$repo")
        workflow=$(gh api "$api/actions/workflows/build.yml" --jq .id)
        gh api "$api/actions/runs/$run" | jq -e --arg branch "$branch" --argjson repo "$repo_id" \
            --argjson workflow "$workflow" --argjson id "$run" '
            select(.id==$id and .repository.id==$repo and .head_repository.id==$repo and
                .head_branch==$branch and .workflow_id==$workflow and .path==".github/workflows/build.yml"
                and (.head_sha | test("^[a-f0-9]{40}$"))
                and (.event=="push" or .event=="schedule" or .event=="workflow_dispatch"))'
        ;;
    unzip)
        id=$2 digest=$3 dest=$4
        [[ "$id" =~ ^[1-9][0-9]*$ && "$digest" =~ ^sha256:[a-f0-9]{64}$ && ! -e "$dest" ]]
        zip=$(mktemp)
        trap 'rm -f -- "$zip"' EXIT
        python3 "$scripts/xao/github_api.py" "$id" "$zip" --wait-budget "${FIRMWARE_READ_WAIT_SECONDS:-420}"
        printf '%s  %s\n' "${digest#sha256:}" "$zip" | sha256sum --check --strict >&2
        python3 "$scripts/recover-archive.py" zip "$zip" "$dest"
        ;;
    *) echo 'Expected run ID or unzip ARTIFACT_ID DIGEST DESTINATION' >&2; exit 2 ;;
esac
