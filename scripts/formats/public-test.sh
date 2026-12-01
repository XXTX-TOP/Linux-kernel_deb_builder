#!/usr/bin/env bash
set -euo pipefail
tag=$1 platform=$2
[[ $tag =~ ^formats-v[0-9]+\.[0-9]+(\.[0-9]+)?-r[1-9][0-9]*$ ]]
repo=$GITHUB_REPOSITORY
owner=${repo%/*}
site="https://${owner,,}.github.io/${repo#*/}/repos/$tag"
release="https://github.com/$repo/releases/download/$tag"
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cd "$dir"
# GitHub's CDN can return HTTP 618 for a cached, expired asset redirect.
download_release() {
    local name=$1 dest=$2
    local url="$release/$name"
    curl --retry 3 --proto '=https' --proto-redir '=https' -fsSLo "$dest" "$url" ||
        curl --retry 3 --retry-all-errors --proto '=https' --proto-redir '=https' -fsSLo "$dest" "$url?fresh=$(date +%s)-$$"
}
for file in "input-$arch.json" SHA256SUMS SHA256SUMS.sig; do
    download_release "$file" "$file"
done
gpg --batch --dearmor -o key.gpg "$GITHUB_WORKSPACE/keys/release.asc"
gpgv --keyring ./key.gpg SHA256SUMS.sig SHA256SUMS
hash=$(sha256sum "input-$arch.json")
grep -Fxq "$hash" SHA256SUMS
version=$(jq -er --arg arch "$arch" 'select(.arch==$arch) | .version' "input-$arch.json")
krel=$(jq -er .kernelrelease "input-$arch.json")
[[ $tag == "formats-v$version-r"* && $version =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]]
[[ $krel =~ ^[0-9][0-9a-zA-Z.+~-]+$ ]]
if [[ -n ${GITHUB_OUTPUT:-} ]]; then
    printf 'version=%s\nkernel=%s\n' "$version" "$krel" >> "$GITHUB_OUTPUT"
fi
printf '%s\n' "$krel" > kernelrelease
if [[ $platform == pacman ]]; then
    [[ $arch == amd64 ]]
    curl --retry 3 -fsSLo pacman.conf "$site/pacman.conf"
    expected_img=docker.io/library/archlinux@sha256:bddb91b7a73f31ed6be307fc8ec75e5dd59ff8ccf6c5a1bbb8205f14702c6b4a
    docker run --rm --init -v "$PWD/pacman.conf:/xxtx.conf:ro" -v "$GITHUB_WORKSPACE/keys/release.asc:/key.asc:ro" \
        -e "KREL=$krel" "$expected_img" bash -ec '
        pacman-key --init; pacman-key --populate archlinux
        fingerprint=F80FA41A60A38A65F3FA5C15E2CA2BED04CC7B7D
        pacman-key --add /key.asc && pacman-key --lsign-key "$fingerprint"
        grep -Fxq "SigLevel = Required DatabaseRequired" /xxtx.conf
        cat /xxtx.conf >> /etc/pacman.conf
        mkdir -p /etc/mkinitcpio.conf.d
        echo "HOOKS=(base udev modconf block filesystems)" > /etc/mkinitcpio.conf.d/xxtx.conf
        name="linux-xxtxtop-$KREL"
        pacman -Syu --noconfirm "xxtx/$name" "xxtx/$name-headers"
        pacman -Q "$name" "$name-headers"; test -s "/usr/lib/modules/$KREL/vmlinuz"
        pacman -Rns --noconfirm "$name" "$name-headers"
        test ! -e "/usr/lib/modules/$KREL/vmlinuz"'
else
    formats="$GITHUB_WORKSPACE/scripts/formats"
    image=$(jq -ser --arg distro "$platform" --arg arch "$arch" 'add | .[$distro][$arch]|strings' \
        "$formats/rpm-targets.json" "$formats/public-rpm-targets.json")
    curl --retry 4 -fsSLo xxtx.repo "$site/xxtx-$arch.repo"
    grep -Fxq 'repo_gpgcheck=1' xxtx.repo
    grep -Fxq 'gpgcheck=1' xxtx.repo
    grep -Fxq "baseurl=$site/rpm/$arch/" xxtx.repo
    # Establish the project key from the checked-out repository for this independent client.
    sed -i 's@^gpgkey=.*@gpgkey=file:///project-key.asc@' xxtx.repo
    cache_mount=()
    repodir=/etc/yum.repos.d
    if [[ $platform == openSUSE-* ]]; then
        repodir=/etc/zypp/repos.d
        printf 'pkg_gpgcheck=1\nkeeppackages=1\n' >> xxtx.repo
        # libzypp resolves package hrefs against the metadata host and ignores xml:base.
        # Seed its normal package cache with the exact two signed Release assets.
        case "$arch" in amd64) machine=x86_64 ;; arm64) machine=aarch64 ;; esac
        mkdir packages
        count=0
        while read -r digest name; do
            [[ $name == "kernel-xxtxtop-$krel-"*".$machine.rpm" ]] || continue
            [[ $name =~ ^[0-9a-zA-Z._+~-]+\.rpm$ ]]
            download_release "$name" "packages/$name"
            printf '%s  %s\n' "$digest" "packages/$name" | sha256sum --strict -c -
            count=$((count + 1))
        done < SHA256SUMS
        [[ $count == 2 ]]
        cache_mount=(-v "$PWD/packages:/var/cache/zypp/packages/xxtx-$arch")
    fi
    docker pull --platform "linux/$arch" "$image"
    [[ $(docker image inspect "$image" --format '{{.Architecture}}') == "$arch" ]]
    docker run --rm -v "$GITHUB_WORKSPACE/keys/release.asc:/project-key.asc:ro" -v "$PWD/xxtx.repo:$repodir/xxtx.repo:ro" \
        "${cache_mount[@]}" -v "$formats:/checks:ro" -e "DISTRO=$platform" -e "RPM_ARCH=$arch" -e "KREL=$krel" \
        "$image" bash /checks/public-rpm-client.sh
fi
