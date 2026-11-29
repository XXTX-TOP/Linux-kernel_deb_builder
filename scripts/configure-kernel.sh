#!/usr/bin/env bash
# Run in the kernel source root. The build host and target architecture must match.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
arch=${1:?expected Debian architecture}
profile=${2:-generic}
custom=${3:-}
if [[ -n "${KBUILD_OUTPUT:-}" ]]; then mkdir -p -- "$KBUILD_OUTPUT"; fi
out=$(cd "${KBUILD_OUTPUT:-.}" && pwd -P)
config_file="$out/.config"
case "$arch" in
    amd64) karch=x86_64; arch_symbol=X86_64 ;;
    arm64) karch=arm64; arch_symbol=ARM64 ;;
    *) echo "Unsupported architecture: $arch" >&2; exit 2 ;;
esac
configure_make=(make "ARCH=$karch")
if [[ "$out" != "$(pwd -P)" ]]; then configure_make+=("O=$out"); fi
if [[ -n "${KERNEL_CC:-}" ]]; then configure_make+=("CC=$KERNEL_CC"); fi
case "$profile" in
    minimal)
        if [[ -n "$custom" ]]; then echo 'A full custom config requires the generic profile' >&2; exit 2; fi
        cat "$repo/configs/minimal/common.config" "$repo/configs/minimal/$arch.config" > "$out/.minimal.config"
        "${configure_make[@]}" "KCONFIG_ALLCONFIG=$out/.minimal.config" alldefconfig
        ;;
    generic|balanced)
        if [[ "$profile" == balanced && -n "$custom" ]]; then
            echo 'A full custom config requires the generic profile' >&2
            exit 2
        fi
        if [[ -n "$custom" ]]; then
            case "$custom" in
                config|config-x/*|configs/custom/*) ;;
                *) echo 'Choose a tracked config, config-x/ or configs/custom/ file' >&2; exit 2 ;;
            esac
            # Read a committed blob rather than following filesystem links.
            git -C "$repo" cat-file blob "HEAD:$custom" > "$config_file"
            if ! grep -Fxq "CONFIG_$arch_symbol=y" "$config_file"; then
                echo "$custom must be a complete $arch kernel configuration" >&2
                exit 1
            fi
            scripts/config --file "$config_file" --set-str LOCALVERSION "-$arch-xxtxtop-custom" --disable LOCALVERSION_AUTO
        elif [[ "$arch" == amd64 ]]; then
            cp "$repo/config" "$config_file"
        else
            "${configure_make[@]}" defconfig
            scripts/kconfig/merge_config.sh -m -O "$out" "$config_file" "$repo/config-x/arm64/desktop.config"
        fi
        if [[ "$profile" == balanced ]]; then
            scripts/kconfig/merge_config.sh -m -O "$out" "$config_file" "$repo/configs/balanced/common.config"
            scripts/config --file "$config_file" --set-str LOCALVERSION "-$arch-xxtxtop-balanced" --disable LOCALVERSION_AUTO
        fi
        ;;
    *) echo "Unknown kernel profile: $profile" >&2; exit 2 ;;
esac
fragments=()
distribution=${DISTRIBUTION:-upstream}
hardware=${HARDWARE:-generic}
if [[ $distribution != upstream || $hardware != generic ]]; then
    variant=$(python3 "$repo/scripts/native-variant.py" "$arch" "$distribution" "$hardware")
    while IFS= read -r fragment; do fragments+=("$repo/$fragment"); done < <(jq -r '.fragments[]' <<< "$variant")
    scripts/kconfig/merge_config.sh -m -O "$out" "$config_file" "${fragments[@]}"
    label=$profile
    if [[ -n $custom ]]; then label=custom; fi
    localversion="-$arch-xxtxtop-$label$(jq -r .suffix <<< "$variant")"
    scripts/config --file "$config_file" --set-str LOCALVERSION "$localversion" --disable LOCALVERSION_AUTO
fi
bash "$repo/config_setup.sh" "$config_file"
"${configure_make[@]}" olddefconfig
if ((${#fragments[@]})); then
    python3 "$repo/scripts/cross-evidence.py" config "$config_file" "${fragments[@]}"
    grep -Fxq "CONFIG_LOCALVERSION=\"$localversion\"" "$config_file"
fi
python3 "$repo/scripts/audit-kconfig.py" "$arch" "$profile" "$config_file" "$out/config-features.tsv"
