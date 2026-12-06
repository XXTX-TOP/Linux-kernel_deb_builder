#!/usr/bin/env bash
# Expose the signed APT repository and its Debian packages in one draft publication.
set -euo pipefail
trap 'echo "[E5001] Publication failed at line $LINENO" >&2' ERR
if [[ $# != 3 ]]; then
    echo "[E1001] Usage: $0 ASSETS VERSION REVISION" >&2
    exit 2
fi
assets=$1 version=$2 revision=$3
[[ -d "$assets" && -s "$assets/SHA256SUMS.sig" && "$version" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]
[[ "$revision" =~ ^[1-9][0-9]*$ && "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]
case ${RELEASE_CHANNEL:-stable} in stable|exact) ;; *) exit 2 ;; esac
tag="kernel-v$version-r$revision"
api="repos/$GITHUB_REPOSITORY"
ref="https://github.com/$GITHUB_REPOSITORY/releases/download/$tag"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
# A failed page request must never be interpreted as a missing draft.
gh api --paginate --slurp "$api/releases?per_page=100" > "$work/pages"
jq --arg tag "$tag" 'first(.[][] | select(.tag_name==$tag)) // {}' "$work/pages" > "$work/release"
refs=$(gh api "$api/git/matching-refs/tags/$tag" --jq '.[].ref')
verify_tag() {
    local commit
    commit=$(gh api "$api/commits/$tag" --jq .sha)
    if [[ "$commit" != "$GITHUB_SHA" ]]; then
        echo "[E5001] Tag $tag points to $commit, expected $GITHUB_SHA" >&2
        return 1
    fi
}
if grep -Fxq "refs/tags/$tag" <<< "$refs"; then verify_tag; fi
local_assets() {
    (cd "$assets" && sha256sum -- * | LC_ALL=C sort)
}
check_public_assets() {
    local id=$1
    gh api --paginate "$api/releases/$id/assets?per_page=100" \
        --jq '.[] | select(.state=="uploaded") | "\(.digest | sub("^sha256:";""))  \(.name)"' > "$work/remote"
    local_assets > "$work/local"
    LC_ALL=C sort -o "$work/remote" "$work/remote"
    diff -u "$work/local" "$work/remote"
}

cat > "$work/notes" <<EOF
Linux $version，Debian 修订 $revision。amd64 和 arm64 均已通过 QEMU 启动验证，并在 Debian 12、Debian 13、Ubuntu 22.04、24.04 和 26.04 中通过签名 APT 元包安装验证。
测试提交为 \`$GITHUB_SHA\`，每个架构的配置、构建记录和启动日志均随包提供。

APT 地址为 $ref/ ，suite 为 \`./\`。滚动更新地址为 https://github.com/$GITHUB_REPOSITORY/releases/latest/download/ 。
安装元包 \`linux-xxtxtop-desktop\` 可获得镜像和配套头文件。公钥指纹、APT 配置步骤和验证方法见仓库 README。
EOF
id=$(jq -r '.id // empty' "$work/release")
if [[ -n "$id" ]]; then
    if [[ $(jq -r .draft "$work/release") == false ]]; then
        verify_tag
        check_public_assets "$id"
        echo "Verified existing release $tag"
        exit 0
    fi
else
    gh release create "$tag" --verify-tag --draft --title "Linux Kernel $version · r$revision" --notes-file "$work/notes"
fi
gh release upload "$tag" "$assets"/* --clobber
id=$(gh release view "$tag" --json databaseId --jq .databaseId)
check_public_assets "$id"
# The API returns 404 for the first publication. Treat every other HTTP failure as fatal.
if gh api --include "$api/releases/latest" > "$work/latest"; then
    previous=$(sed '1,/^\r\{0,1\}$/d' "$work/latest" | jq -er .tag_name)
elif awk 'NR==1 && $2==404 {found=1} END {exit !found}' "$work/latest"; then
    previous=''
else
    echo "[E5001] Could not determine the current latest release" >&2
    exit 1
fi
latest=true
if [[ ${RELEASE_CHANNEL:-stable} == exact ]]; then latest=false; fi
if [[ "$previous" =~ ^kernel-v([0-9.]+)-r([0-9]+)$ ]] &&
   dpkg --compare-versions "$version-$revision" lt "${BASH_REMATCH[1]}-${BASH_REMATCH[2]}"; then
    latest=false
fi
gh release edit "$tag" --draft=false "--latest=$latest" --notes-file "$work/notes"
verify_tag
