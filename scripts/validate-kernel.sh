#!/usr/bin/env bash
set -euo pipefail
bundle=$(realpath "$1")
repo=$(cd "$(dirname "$0")/.." && pwd)
cd "$bundle"
sha256sum -c SHA256SUMS
arch=$(dpkg --print-architecture)
distribution=${DISTRIBUTION:-upstream}
hardware=${HARDWARE:-generic}
jq -e --arg arch "$arch" --arg version "$VERSION" --arg profile "$PROFILE" \
    --arg distro "$distribution" --arg board "$hardware" \
    '.arch==$arch and .version==$version and .profile==$profile and
     (.distribution // "upstream")==$distro and (.hardware // "generic")==$board' build-info.json >/dev/null
if [[ $distribution != upstream || $hardware != generic ]]; then
    python3 "$repo/scripts/native-variant.py" "$arch" "$distribution" "$hardware" --check-bundle "$bundle" >/dev/null
fi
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
image_ref=''
if [[ $distribution != upstream ]]; then
    evidence=$(mktemp -d)
    trap 'rm -rf -- "$evidence"' EXIT
    bash "$repo/scripts/lab/distro-package.sh" "$distribution" "$arch" "$bundle" "$evidence" || {
        for file in "$evidence"/*; do if [[ -f $file ]]; then cp "$file" "distro-${file##*/}"; fi; done
        exit 1
    }
    image_ref=$(<"$evidence/image-ref.txt")
    cp "$evidence/os-release" distro-os-release.txt
    cp "$evidence/install.log" distro-install.log
fi
image_bytes=$(stat -c %s -- "linux-image-${release}_${ver}_${arch}.deb")
headers_bytes=$(stat -c %s -- "linux-headers-${release}_${ver}_${arch}.deb")
jq --arg commit "$(git -C "$repo" rev-parse HEAD)" --argjson boot "$boot" \
    --argjson image "$image_bytes" --argjson headers "$headers_bytes" --arg image_ref "$image_ref" \
    '.tested_commit=$commit | .qemu_boot_passed=$boot | .compatibility_passed=true |
     .image_bytes=$image | .headers_bytes=$headers |
     if $image_ref!="" then .distribution_validation={passed:true,image:$image_ref} else . end' build-info.json > info.tmp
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
