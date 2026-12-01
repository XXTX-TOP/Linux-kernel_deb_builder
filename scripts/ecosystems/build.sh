#!/usr/bin/env bash
set -euo pipefail
kind=$1 bundle=$(realpath "$2") out=$(realpath -m "$3")
repo=$(cd "$(dirname "$0")/../.." && pwd)
scripts="$repo/scripts/ecosystems"
stage=$(mktemp -d)
chmod 755 "$stage"
trap 'rm -rf -- "$stage"' EXIT
bash "$scripts/stage.sh" "$bundle" "$stage"
info="$stage/input.json"
arch=$(jq -er .arch "$info")
version=$(jq -er .version "$info")
rel=$(jq -er .kernelrelease "$info")
revision=$(jq -er '.deb_version|split("-")|last' "$info")
mkdir -p "$out"
cp "$info" "$out/"
image() { docker pull --platform "linux/$arch" "$1"; [[ $(docker image inspect --format '{{.Architecture}}' "$1") == "$arch" ]]; }
case "$kind" in
alpine)
    base=alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2
    image "$base"
    mkdir -p "$stage/upstream/linux" "$stage/headers"
    bash "$repo/scripts/verified-source.sh" "$version" "$(jq -er .source "$info")" "$stage/upstream"
    [[ $(<"$stage/upstream/upstream.fingerprint") == "$(jq -er .upstream_signer "$info")" ]]
    packages=("$bundle"/linux-headers-*.deb)
    [[ ${#packages[@]} == 1 && $(dpkg-deb -f "${packages[0]}" Architecture) == "$arch" ]]
    dpkg-deb -x "${packages[0]}" "$stage/headers"
    docker run --rm -v "$stage/upstream/linux:/source:ro" -v "$stage/headers:/headers" \
        -v "$stage:/stage:ro" -v "$scripts:/scripts:ro" -v "$out:/out" "$base" \
        sh -ec 'apk add --no-cache bash; exec bash /scripts/alpine.sh'
    ;;
nix|nixos)
    base=nixos/nix:2.30.3@sha256:d378876de1dca0534fc9fd3c03b1c6adf28447b87b65cb352060871570ace15b
    image "$base"
    if [[ $kind == nix ]]; then
        cp "$stage/linux-runtime.tar.gz" "$scripts/default.nix" "$out/"
    else
        mkdir -p "$stage/upstream/linux"
        bash "$repo/scripts/verified-source.sh" "$version" "$(jq -er .source "$info")" "$stage/upstream"
        signer=$(<"$stage/upstream/upstream.fingerprint")
        [[ $signer == "$(jq -er .upstream_signer "$info")" ]]
        digest=$(sha256sum "$stage/upstream/linux-$version.tar.xz")
        jq -n --arg url "$(jq -er .source "$info")" --arg sha256 "${digest%% *}" --arg signer "$signer" \
            '{$url,$sha256,$signer}' > "$out/verified-source.json"
        cp "$scripts/nixos-packages.nix" "$stage/kernel.config" "$out/"
    fi
    # nixpkgs never follows a moving channel during this build.
    nixpkgs=2ced669bc364aaadc953d5891c0d3edb6f521a00
    curl -fsSL --retry 3 "https://codeload.github.com/NixOS/nixpkgs/tar.gz/$nixpkgs" -o "$stage/nixpkgs.tar.gz"
    mkdir "$stage/nixpkgs"
    tar -xzf "$stage/nixpkgs.tar.gz" --strip-components=1 -C "$stage/nixpkgs"
    if [[ $kind == nix ]]; then
        docker run --rm -v "$out:/result" -v "$stage/nixpkgs:/nixpkgs:ro" -e NIX_PATH=nixpkgs=/nixpkgs \
            "$base" sh -ec 'cd /result; path=$(nix-build --option sandbox false --no-out-link default.nix)
                nix-store --verify-path "$path"; nix-store --export "$path" > kernel.nix-export
                printf "%s\n" "$path" > store-path'
        docker run --rm --network none -v "$out:/result:ro" -e "RELEASE=$rel" "$base" sh -ec '
            path=$(nix-store --import < /result/kernel.nix-export)
            test "$path" = "$(cat /result/store-path)"
            nix-store --verify-path "$path"
            test -s "$path/boot/vmlinuz-$RELEASE" && test -f "$path/lib/modules/$RELEASE/modules.builtin"'
    else
        docker run --rm -v "$out:/result" -v "$stage/nixpkgs:/nixpkgs:ro" -e NIX_PATH=nixpkgs=/nixpkgs \
            -e "EXPECTED=$rel-nix" "$base" sh -ec 'cd /result
                path=$(nix-build --option sandbox false --option cores "$(nproc)" --no-out-link \
                    -E "(import ./nixos-packages.nix {}).kernel")
                nix-store --verify-path "$path"
                test -s "$path/bzImage" || test -s "$path/Image"
                printf "%s\n" "$path" > store-path
                modpath=$(nix-build --option sandbox false --no-out-link -E "(import ./nixos-packages.nix {}).kernel.modules")
                test -s "$modpath/lib/modules/$EXPECTED/modules.builtin"
                nix-store --export "$path" "$modpath" > kernel.nix-export'
    fi
    printf '%s\n' "$nixpkgs" > "$out/nixpkgs-revision"
    ;;
gentoo)
    if [[ $arch == amd64 ]]; then
        base=gentoo/stage3@sha256:b49a69efcf22e141a2cc5e6a08fe75d651463d8ecec0ec055c2da4b97056ec89
    else
        base=gentoo/stage3@sha256:1d0a611459f627b63b2cb4e0616fef808e27855318445251ce66d34ff6068ea3
    fi
    image "$base"
    portage=gentoo/portage@sha256:05f60345bf5469dcecb7619fd007e697e006c5e488ab4112249d0aef6bc724d3
    p=$(docker create --platform linux/amd64 "$portage" /bin/true)
    docker cp "$p:/var/db/repos/gentoo" "$stage/portage"
    docker rm "$p"
    overlay="$out/overlay"
    dir="$overlay/sys-kernel/xxtx-kernel-bin"
    mkdir -p "$dir" "$overlay/profiles" "$overlay/metadata" "$out/distfiles"
    printf 'xxtx\n' > "$overlay/profiles/repo_name"
    printf 'sys-kernel\n' > "$overlay/profiles/categories"
    printf 'masters = gentoo\nthin-manifests = true\n' > "$overlay/metadata/layout.conf"
    dist="linux-$rel-r$revision.tar.gz"
    cp "$stage/linux-runtime.tar.gz" "$out/distfiles/$dist"
    ebuild="xxtx-kernel-bin-$version-r$revision.ebuild"
    sed -e "s/@RELEASE@/$rel/g" -e "s/@DIST@/$dist/g" -e "s/@VERSION@/$version/g" \
        -e "s/@KEYWORD@/$arch/g" "$scripts/gentoo.ebuild" > "$dir/$ebuild"
    docker run --rm -v "$stage/portage:/var/db/repos/gentoo:ro" -v "$overlay:/var/db/repos/xxtx" \
        -v "$out/distfiles:/var/cache/distfiles" -v "$scripts:/scripts:ro" -e "RELEASE=$rel" \
        -e "VERSION=$version-r$revision" -e "EBUILD_FILE=$ebuild" "$base" bash /scripts/gentoo-test.sh
    ;;
bootc)
    base=quay.io/fedora/fedora-bootc:44@sha256:ecc0d862003819850a13f71780454002a4ed1267056dc092ae310bf7aa79433c
    image "$base"
    cp "$scripts/Containerfile" "$stage/"
    printf '*\n!root/\n!root/**\n!Containerfile\n' > "$stage/.dockerignore"
    docker build --build-arg "BASE=$base" --build-arg "KERNELRELEASE=$rel" -f "$stage/Containerfile" -t xxtx-kernel:validated "$stage"
    docker run --rm --network none --entrypoint /bin/bash -e "RELEASE=$rel" xxtx-kernel:validated -ec '
        dir="/usr/lib/modules/$RELEASE"; test -s "$dir/vmlinuz"; test -s "$dir/initramfs.img"
        lsinitrd "$dir/initramfs.img" > /tmp/list
        grep -Eq "(^|[[:space:]])(usr/)?lib/systemd/systemd($|[[:space:]])|[[:space:]]init( -> |$)" /tmp/list
        bootc container lint'
    skopeo copy docker-daemon:xxtx-kernel:validated "oci-archive:$out/kernel-bootc.oci.tar:xxtx"
    skopeo inspect "oci-archive:$out/kernel-bootc.oci.tar" > "$out/oci-inspect.json"
    jq -e --arg arch "$arch" '.Architecture==$arch and .Os=="linux"' "$out/oci-inspect.json"
    ;;
*) echo "Choose alpine, nix, nixos, gentoo or bootc" >&2; exit 2;;
esac
(cd "$out" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
