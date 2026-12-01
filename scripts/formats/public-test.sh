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
for file in "input-$arch.json" SHA256SUMS SHA256SUMS.sig; do
    curl --retry 4 --proto '=https' --proto-redir '=https' -fsSLo "$file" "$release/$file"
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
    image=$(jq -er --arg distro "$platform" --arg arch "$arch" '.[$distro][$arch]|strings' "$GITHUB_WORKSPACE/scripts/formats/rpm-targets.json")
    curl --retry 4 -fsSLo xxtx.repo "$site/xxtx-$arch.repo"
    grep -Fxq 'repo_gpgcheck=1' xxtx.repo
    grep -Fxq 'gpgcheck=1' xxtx.repo
    grep -Fxq "baseurl=$site/rpm/$arch/" xxtx.repo
    # Establish the project key from the checked-out repository for this independent client.
    sed -i 's@^gpgkey=.*@gpgkey=file:///project-key.asc@' xxtx.repo
    docker run --rm -v "$GITHUB_WORKSPACE/keys/release.asc:/project-key.asc:ro" -v "$PWD/xxtx.repo:/etc/yum.repos.d/xxtx.repo:ro" \
        -v "$GITHUB_WORKSPACE/scripts/formats/dnf-install.sh:/dnf-install.sh:ro" -e "DISTRO=$platform" \
        -v "$GITHUB_WORKSPACE/scripts/formats/rpm-verify.sh:/verify.sh:ro" -e "ARCH=$arch" -e "KREL=$krel" "$image" bash -ec '
        rpm --import /project-key.asc
        dnf -y --disablerepo="*" --enablerepo="xxtx-$ARCH" makecache
        bash /dnf-install.sh "$DISTRO" "xxtx-$ARCH" install "kernel-xxtxtop-$KREL" "kernel-xxtxtop-$KREL-devel"
        bash /verify.sh "$KREL"
        test -s "/boot/initramfs-$KREL.img"
        # dracut can bring systemd-udev into a minimal container on first install.
        # Leave its distro-protected dependencies in place when retiring the kernel.
        dnf -y --disablerepo="*" --setopt=clean_requirements_on_remove=False remove "kernel-xxtxtop-$KREL" "kernel-xxtxtop-$KREL-devel"
        test ! -e "/boot/vmlinuz-$KREL"'
fi
