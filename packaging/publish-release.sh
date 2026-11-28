#!/usr/bin/env bash
# Upload everything to a draft first. Publishing it makes both downloads and APT visible.
set -euo pipefail
assets=$1 version=$2 revision=$3
tag="kernel-v$version-r$revision"
ref="https://github.com/$GITHUB_REPOSITORY/releases/download/$tag"
notes=$(mktemp)
trap 'rm -f -- "$notes"' EXIT
cat > "$notes" <<EOF
Linux $version，Debian 修订 $revision。amd64 和 arm64 均已通过 QEMU 启动验证。
构建提交为 \`$GITHUB_SHA\`，每个架构的配置、构建记录和启动日志均随包提供。

APT 地址：$ref/ （suite 为 \`./\`），滚动更新地址为 https://github.com/$GITHUB_REPOSITORY/releases/latest/download/ 。
安装元包 \`linux-xxtxtop-desktop\` 可获得镜像和配套头文件。公钥指纹、APT 配置步骤和验证方法见仓库 README。
EOF
if gh release view "$tag" --json isDraft >/dev/null 2>&1; then
    if [[ $(gh release view "$tag" --json isDraft --jq .isDraft) == false ]]; then
        echo "Release $tag is already public"
        exit 0
    fi
else
    gh release create "$tag" --target "$GITHUB_SHA" --draft --title "Linux Kernel $version · r$revision" --notes-file "$notes"
fi
gh release upload "$tag" "$assets"/* --clobber
gh release edit "$tag" --draft=false --latest --notes-file "$notes"
