#!/usr/bin/env bash
# Package the verified Debian payload with Arch's native makepkg and ALPM hooks.
set -euo pipefail
stage=$(realpath "$1"); out=$(realpath "$2"); release=$3 arch=$4 revision=$5
[[ $arch == amd64 ]] || { echo "The official Arch Linux build image supports x86_64 only." >&2; exit 2; }
[[ $release =~ ^[0-9][0-9A-Za-z.+_~-]*$ && $revision =~ ^[1-9][0-9]*$ ]]
version=$(jq -er .version "$out/input.json")
[[ $version =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?(-rc[1-9][0-9]*)?$ ]]
# Use the official x86_64 manifest directly. It includes Arch's trusted package keyring.
image=docker.io/library/archlinux@sha256:bddb91b7a73f31ed6be307fc8ec75e5dd59ff8ccf6c5a1bbb8205f14702c6b4a
base="linux-xxtxtop-${release,,}"; base=${base//\~/_}
test_script=$(cd "$(dirname "$0")" && pwd)/test-pacman.sh
mkdir -p "$out/pacman"
docker pull --platform linux/amd64 "$image"
[[ $(docker image inspect "$image" --format '{{.Architecture}}') == amd64 ]]
docker run --rm --init --platform linux/amd64 \
    --mount "type=bind,src=$stage/image,dst=/payload/image,readonly" \
    --mount "type=bind,src=$stage/headers,dst=/payload/headers,readonly" \
    --mount "type=bind,src=$out/pacman,dst=/result" \
    --mount "type=bind,src=$test_script,dst=/test-pacman.sh,readonly" \
    -e "KERNEL=$release" -e "BASE=$base" -e "VERSION=${version/-rc/rc}" -e "REVISION=$revision" \
    -e SOURCE_DATE_EPOCH -i "$image" bash -s <<'INNER'
set -euo pipefail
export LC_ALL=C
[[ $(uname -m) == x86_64 ]]
pacman -Syu --noconfirm --needed base-devel mkinitcpio kmod libelf bc
useradd --create-home builder
pkgroot=/home/builder
for part in image headers; do
    name=$BASE
    [[ $part == image ]] || name+=-headers
    dir=$pkgroot/$part
    install -d -o builder -g builder "$dir"
    {
        printf 'pkgname=%q\npkgver=%q\npkgrel=%q\n_kernel=%q\n_base=%q\n_part=%q\n' "$name" "$VERSION" "$REVISION" "$KERNEL" "$BASE" "$part"
        cat <<'PKG'
pkgdesc="XXTX Linux kernel ${_part} for ${_kernel}"
arch=('x86_64')
url='https://github.com/XXTX-TOP/Linux-kernel_deb_builder'
license=('GPL-2.0-only')
options=('!strip' '!debug')
if [[ $_part == image ]]; then
    depends=('kmod' 'mkinitcpio')
else
    depends=("${_base}=${pkgver}-${pkgrel}")
fi

package() {
    cp -a --no-preserve=ownership "/payload/${_part}/." "${pkgdir}/"
    if [[ $_part == image ]]; then
        local modules="${pkgdir}/usr/lib/modules/${_kernel}"
        mv "${pkgdir}/boot/vmlinuz-${_kernel}" "${modules}/vmlinuz"
        printf '%s\n' "${_base}" > "${modules}/pkgbase"
        # The headers package alone owns this link. depmod owns generated indexes.
        rm -f -- "${modules}/build" "${modules}"/modules.{alias,alias.bin,dep,dep.bin,devname,softdep,symbols,symbols.bin,builtin.bin,builtin.alias.bin,weakdep}
    fi
}
PKG
    } > "$dir/PKGBUILD"
    (cd "$dir" && runuser -u builder -- makepkg --nodeps --noconfirm)
    pkgs=("$dir"/*.pkg.tar.zst)
    [[ ${#pkgs[@]} == 1 && -f ${pkgs[0]} ]]
    install -m644 "${pkgs[0]}" /result/
done
bash /test-pacman.sh /result "$BASE" "$KERNEL" "$VERSION-$REVISION"
INNER
