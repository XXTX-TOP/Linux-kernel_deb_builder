#!/usr/bin/env bash
set -euo pipefail
bundle=$(realpath "$1")
repo=$(cd "$(dirname "$0")/.." && pwd)
cd "$bundle"
sha256sum -c SHA256SUMS
arch=$(dpkg --print-architecture)
jq -e --arg arch "$arch" --arg version "$VERSION" --arg profile "$PROFILE" \
    '.arch==$arch and .version==$version and .profile==$profile' build-info.json >/dev/null
release=$(jq -r .kernelrelease build-info.json)
ver=$(jq -r .deb_version build-info.json)
bash "$repo/scripts/check-packages.sh" "$bundle" "$release" "$arch" "$ver"
boot=false
if [[ "$TEST_BOOT" == true ]]; then
    image=(linux-image-"${release}"_*.deb)
    bash "$repo/scripts/boot-test.sh" "${image[0]}" "$release" "$bundle/boot.log"
    boot=true
fi
bash "$repo/scripts/compat-test.sh" "$bundle" 2>&1 | tee compatibility.log
jq --arg commit "$(git -C "$repo" rev-parse HEAD)" --argjson boot "$boot" \
    '.tested_commit=$commit | .qemu_boot_passed=$boot | .compatibility_passed=true' build-info.json > info.tmp
/usr/bin/python3 -m jsonschema --instance info.tmp "$repo/schemas/build-info.schema.json"
mv info.tmp build-info.json
rm SHA256SUMS
sha256sum -- * > SHA256SUMS
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    {
        printf '### Linux %s · %s · %s\n\n' "$VERSION" "$arch" "$PROFILE"
        printf '| 项目 | 实测结果 |\n| --- | --- |\n'
        printf '| 编译耗时 | %s 秒 |\n' "$(jq -r .compile_seconds build-info.json)"
        printf '| Debian 包大小 | %s |\n' "$(du -ch -- *.deb | tail -1 | cut -f1)"
        printf '| QEMU 启动 | %s |\n| Debian / Ubuntu 安装测试 | 通过 |\n' "$boot"
        if [[ -f ccache.txt ]]; then cat ccache.txt; fi
    } >> "$GITHUB_STEP_SUMMARY"
fi
