#!/usr/bin/env bash
# The software's build commit is bound inside its signed manifest. The distribution
# tag identifies the repository revision at publication, even when HEAD advances.
set -euo pipefail
tag=$1
[[ $tag =~ ^(alpine|formats|openwrt|openwrt-feed)-v[0-9]+\.[0-9]+(\.[0-9]+)?-r[1-9][0-9]*$ ]]
api="repos/$GITHUB_REPOSITORY"
branch=$(gh api "$api" --jq .default_branch)
for attempt in 1 2 3; do
    if gh api "$api/git/matching-refs/tags/$tag" | jq -e --arg ref "refs/tags/$tag" 'any(.[];.ref==$ref)' > /dev/null; then exit 0; fi
    head=$(gh api "$api/git/ref/heads/$branch" --jq .object.sha)
    if gh api -X POST "$api/git/refs" -f ref="refs/tags/$tag" -f sha="$head" --silent; then exit 0; fi
    sleep "$attempt"
done
exit 1
