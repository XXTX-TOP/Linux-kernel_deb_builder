#!/usr/bin/env bash
# Stage only in-tree modules used by the isolated guest, including dependencies.
set -euo pipefail
root=$(realpath "$1") image=$2 release=$3
full=$(mktemp -d)
trap 'rm -rf -- "$full"' EXIT
dpkg-deb -x "$image" "$full"
modules="lib/modules/$release"
mkdir -p "$root/$modules"
for file in modules.order modules.builtin modules.builtin.modinfo; do
    if [[ -f "$full/$modules/$file" ]]; then cp "$full/$modules/$file" "$root/$modules/"; fi
done
depmod -b "$full" "$release"
for name in virtio_pci virtio_mmio virtio_blk btrfs xfs ntfs3 overlay dummy 8021q wireguard \
    tcp_bbr nf_tables nft_counter zram zsmalloc dm_mod md_mod raid1; do
    if ! modprobe -d "$full" -S "$release" --show-depends "$name" > "$full/depends" 2>/dev/null; then continue; fi
    while read -r verb path _; do
        [[ $verb == insmod && $path == "$full/$modules/"* ]] || continue
        target="$root/${path#"$full/"}"
        mkdir -p "$(dirname "$target")"
        case "$path" in
            *.ko.zst) zstd -dqfc "$path" > "${target%.zst}" ;;
            *.ko.xz) xz -dc "$path" > "${target%.xz}" ;;
            *.ko.gz) gzip -dc "$path" > "${target%.gz}" ;;
            *.ko) cp "$path" "$target" ;;
            *) echo "Unexpected module format: $path" >&2; exit 1 ;;
        esac
    done < "$full/depends"
done
depmod -b "$root" "$release"
