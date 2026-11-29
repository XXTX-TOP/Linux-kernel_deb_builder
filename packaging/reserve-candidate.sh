#!/usr/bin/env bash
# Reserve a release candidate separately from compiling its immutable source revision.
set -euo pipefail
version=${1:?Expected an upstream stable version}
branch=${2:?Expected the default branch}
[[ $version =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ && $GITHUB_RUN_NUMBER =~ ^[1-9][0-9]*$ && $GITHUB_SHA =~ ^[0-9a-f]{40}$ ]]
tag="kernel-v$version-r$GITHUB_RUN_NUMBER"
api="repos/$GITHUB_REPOSITORY"
finish() {
    printf 'reserved=%s\n' "$1" >> "$GITHUB_OUTPUT"
    printf '%s\n' "$2" >> "$GITHUB_STEP_SUMMARY"
}
existing() {
    local refs
    refs=$(gh api "$api/git/matching-refs/tags/$tag") || return 2
    jq -e --arg ref "refs/tags/$tag" 'any(.[]; .ref==$ref)' <<< "$refs" >/dev/null
}
validate_tag() {
    local sha
    sha=$(gh api "$api/commits/$tag" --jq .sha)
    if [[ $sha != "$GITHUB_SHA" ]]; then
        echo "[E5001] $tag points to $sha, expected $GITHUB_SHA" >&2
        exit 1
    fi
    finish true "Reserved $tag at $GITHUB_SHA."
}
# A rerun may still publish an already pinned revision after the branch advances.
if existing; then validate_tag; exit 0; else status=$?; (( status == 1 )) || exit "$status"; fi
advanced() {
    local head
    head=$(gh api "$api/git/ref/heads/$branch" --jq .object.sha) || return 2
    [[ $head =~ ^[0-9a-f]{40}$ ]] || return 2
    [[ $head != "$GITHUB_SHA" ]]
}
if_superseded() {
    if advanced; then
        if [[ ${SCHEDULED_RELEASE:-false} == true ]]; then
            echo 'superseded=true' >> "$GITHUB_OUTPUT"
            finish false "The default branch advanced before XAO reserved $tag. A current candidate can take its place."
            exit 0
        fi
        if [[ $GITHUB_EVENT_NAME == workflow_dispatch ]]; then
            finish false "Requested publication could not reserve $tag after the branch advanced. Native build and validation can proceed."
            exit 1
        fi
        finish false "Default branch advanced before $tag was reserved. Continuing native build and validation without publishing."
        exit 0
    else
        status=$?
        (( status == 1 )) || exit "$status"
    fi
}
if_superseded
if ! gh api --method POST "$api/git/refs" -f "ref=refs/tags/$tag" -f "sha=$GITHUB_SHA" >/dev/null; then
    # Resolve concurrent reservation and a branch update between the reads and POST.
    if existing; then validate_tag; exit 0; else status=$?; (( status == 1 )) || exit "$status"; fi
    if_superseded
    echo "[E5001] Could not reserve $tag on the current branch head." >&2
    exit 1
fi
validate_tag
