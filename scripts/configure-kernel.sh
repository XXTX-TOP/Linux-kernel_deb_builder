#!/usr/bin/env bash
# Run in the kernel source root. The build host and target architecture must match.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
arch=${1:?expected Debian architecture}
profile=${2:-generic}
custom=${3:-}
case "$arch" in
    amd64) karch=x86_64; arch_symbol=X86_64 ;;
    arm64) karch=arm64; arch_symbol=ARM64 ;;
    *) echo "Unsupported architecture: $arch" >&2; exit 2 ;;
esac
case "$profile" in
    minimal)
        if [[ -n "$custom" ]]; then echo 'A full custom config requires the generic profile' >&2; exit 2; fi
        cat "$repo/configs/minimal/common.config" "$repo/configs/minimal/$arch.config" > .minimal.config
        make ARCH="$karch" KCONFIG_ALLCONFIG=.minimal.config alldefconfig
        ;;
    generic)
        if [[ -n "$custom" ]]; then
            case "$custom" in
                config|config-x/*|configs/custom/*) ;;
                *) echo 'Choose a tracked config, config-x/ or configs/custom/ file' >&2; exit 2 ;;
            esac
            # Read a committed blob rather than following filesystem links.
            git -C "$repo" cat-file blob "HEAD:$custom" > .config
            if ! grep -Fxq "CONFIG_$arch_symbol=y" .config; then
                echo "$custom must be a complete $arch kernel configuration" >&2
                exit 1
            fi
            scripts/config --set-str LOCALVERSION "-$arch-xxtxtop-custom" --disable LOCALVERSION_AUTO
        elif [[ "$arch" == amd64 ]]; then
            cp "$repo/config" .config
        else
            make ARCH="$karch" defconfig
            scripts/kconfig/merge_config.sh -m .config "$repo/config-x/arm64/desktop.config"
        fi
        ;;
    *) echo "Unknown kernel profile: $profile" >&2; exit 2 ;;
esac
bash "$repo/config_setup.sh"
make ARCH="$karch" olddefconfig
python3 "$repo/scripts/audit-kconfig.py" "$arch" "$profile" .config config-features.tsv
