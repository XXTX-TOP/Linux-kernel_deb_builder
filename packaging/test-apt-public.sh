#!/usr/bin/env bash
# Probe the same anonymous HTTPS endpoints used by downstream APT clients.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo 'Usage: test-apt-public.sh OWNER/REPOSITORY RELEASE_TAG fixed|rolling|mirror' >&2
    exit 2
fi
repo=$1 tag=$2 route=$3
[[ "$repo" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$ ]]
[[ "$tag" =~ ^kernel-v([0-9]+\.[0-9]+(\.[0-9]+)?)-r([1-9][0-9]*)$ ]]
version="${BASH_REMATCH[1]}-${BASH_REMATCH[3]}"
case "$route" in
    fixed) url="https://github.com/$repo/releases/download/$tag" ;;
    mirror) url="https://github.com/$repo/releases/download/$tag" ;;
    rolling) url="https://github.com/$repo/releases/latest/download" ;;
    *) exit 2 ;;
esac
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
code=$(cd "$(dirname "$0")" && pwd)
for file in InRelease SHA256SUMS SHA256SUMS.sig "build-info-$arch.json"; do
    curl --disable --proto '=https' --proto-redir '=https' --location --fail --silent --show-error \
        --retry 3 --max-time 120 "$url/$file" --output "$work/$file"
done
echo "Testing public APT endpoint $url/ for $tag ($arch)"
if [[ $route == mirror ]]; then
    owner=${repo%%/*}
    mirror="https://${owner,,}.github.io/${repo#*/}/apt/mirrors.txt"
    curl --proto '=https' --proto-redir '=https' --fail --silent --show-error "$mirror" > "$work/mirrors.txt"
    first=$(head -1 "$work/mirrors.txt")
    [[ $first == "$url/"$'\tpriority:1' ]]
    url="mirror+$mirror"
fi
bash "$code/test-apt.sh" "$work" "$version" "$url"
