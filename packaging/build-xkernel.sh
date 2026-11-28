#!/usr/bin/env bash
set -euo pipefail
out=$(realpath "$1")
version=$2
dpkg --validate-version "$version"
repo=$(cd "$(dirname "$0")/.." && pwd)
# The archive uses the source snapshot's date when the builder supplies no epoch.
if [[ -z ${SOURCE_DATE_EPOCH:-} ]]; then
    SOURCE_DATE_EPOCH=$(git -C "$repo" log -1 --format=%ct 2>/dev/null) || SOURCE_DATE_EPOCH=$(date +%s)
fi
export SOURCE_DATE_EPOCH
changelog_date=$(LC_ALL=C date -u -d "@$SOURCE_DATE_EPOCH" '+%a, %d %b %Y %T +0000')
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
mkdir -p "$root/DEBIAN"
cat > "$root/DEBIAN/control" <<EOF
Package: xkernel
Version: $version
Architecture: all
Maintainer: XXTX Linux Kernel <69441812+XXTX-TOP@users.noreply.github.com>
Section: admin
Priority: optional
Depends: apt, python3, python3-apt, init-system-helpers (>= 1.52)
Suggests: grub2-common, systemd
Description: Manage XXTX kernels and record verified local boot fallbacks
 Installs authenticated XXTX metapackages and manages local GRUB trial boots.
EOF
install -Dm755 "$repo/packaging/xkernel/xkernel" "$root/usr/sbin/xkernel"
for unit in xkernel-boot.service xkernel-boot.timer; do
    install -Dm644 "$repo/packaging/xkernel/$unit" "$root/usr/lib/systemd/system/$unit"
done
for script in postinst prerm postrm; do
    install -m755 "$repo/packaging/xkernel/$script" "$root/DEBIAN/$script"
done
install -Dm644 "$repo/docs/xkernel.md" "$root/usr/share/doc/xkernel/README.md"
install -Dm644 "$repo/LICENSE" "$root/usr/share/doc/xkernel/copyright"
mkdir -p "$root/usr/share/man/man8"
gzip -9n < "$repo/packaging/xkernel/xkernel.8" > "$root/usr/share/man/man8/xkernel.8.gz"
sed -e "s/@VERSION@/$version/" -e "s/@DATE@/$changelog_date/" "$repo/packaging/xkernel/changelog.in" \
    | gzip -9n > "$root/usr/share/doc/xkernel/changelog.Debian.gz"
size=$(du --exclude=DEBIAN -ks "$root" | cut -f1)
printf 'Installed-Size: %s\n' "$size" >> "$root/DEBIAN/control"
(cd "$root" && find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum) > "$root/DEBIAN/md5sums"
dpkg-deb --root-owner-group --build "$root" "$out/xkernel_${version}_all.deb"
