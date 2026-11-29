#!/usr/bin/env bash
set -euo pipefail
action=$(cd "$(dirname "$0")" && pwd)
compiler=${1:?expected compiler} digest=${2:-} repo=${3:?expected workflow repository}
[[ $compiler == gcc || $compiler == clang || $compiler == kernel-clang ]]
arch=$(dpkg --print-architecture)
# Only discard optional preinstalled SDKs on GitHub's disposable native runners.
if [[ ${RUNNER_ENVIRONMENT:-} == github-hosted ]]; then
    sudo rm -rf /usr/local/lib/android /usr/share/dotnet
fi
if [[ $compiler == kernel-clang ]]; then
    sudo bash "$action/install.sh" clang
    prefix="$RUNNER_TEMP/xolt-llvm-23.1.6"
    bash "$action/../../../scripts/xolt/kernel-llvm.sh" 23.1.6 "$prefix"
    printf '%s/bin\n' "$prefix" >> "$GITHUB_PATH"
    printf 'KERNEL_TOOLCHAIN_IMAGE=\nXOLT_PROVENANCE=%s/provenance.json\n' "$prefix" >> "$GITHUB_ENV"
    exit 0
fi
if [[ -n "$digest" ]]; then
    if [[ $digest =~ ^sha256:[a-f0-9]{64}$ && $repo =~ ^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$ ]]; then
        ref="ghcr.io/${repo,,}-toolchain-$compiler@$digest"
        config=$(mktemp -d)
        trap 'rm -rf -- "$config"' EXIT
        if [[ -n ${REGISTRY_TOKEN:-} ]]; then
            printf '%s' "$REGISTRY_TOKEN" | docker --config "$config" login ghcr.io \
                -u "$GITHUB_ACTOR" --password-stdin >/dev/null || echo 'Registry login unavailable. Trying public pull.' >&2
        fi
        if docker --config "$config" pull --platform "linux/$arch" "$ref" &&
           bash "$action/verify-image.sh" "$ref" "$compiler" "$repo"; then
            printf 'KERNEL_TOOLCHAIN_IMAGE=%s\n' "$ref" >> "$GITHUB_ENV"
            echo "Using verified native image $ref"
            exit 0
        fi
    fi
    echo '::warning::Pinned toolchain image unavailable or incompatible. Installing native packages.'
fi
printf 'KERNEL_TOOLCHAIN_IMAGE=\n' >> "$GITHUB_ENV"
sudo bash "$action/install.sh" "$compiler"
df -h "$GITHUB_WORKSPACE"
