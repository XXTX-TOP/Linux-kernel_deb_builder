#!/usr/bin/env bash
set -euo pipefail
out=$(realpath "$1")
version=$2
dpkg --validate-version "$version"
repo=$(cd "$(dirname "$0")/.." && pwd)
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
Depends: apt, dpkg, python3, python3-apt, init-system-helpers
Suggests: grub2-common, systemd
Description: Manage XXTX kernels and record verified local boot fallbacks
 Installs authenticated XXTX metapackages and manages local GRUB trial boots.
EOF
install -Dm755 "$repo/packaging/xkernel/xkernel" "$root/usr/sbin/xkernel"
for unit in xkernel-boot.service xkernel-boot.timer; do
    install -Dm644 "$repo/packaging/xkernel/$unit" "$root/lib/systemd/system/$unit"
done
for script in postinst prerm postrm; do
    install -m755 "$repo/packaging/xkernel/$script" "$root/DEBIAN/$script"
done
install -Dm644 "$repo/docs/xkernel.md" "$root/usr/share/doc/xkernel/README.md"
install -Dm644 "$repo/LICENSE" "$root/usr/share/doc/xkernel/copyright"
dpkg-deb --root-owner-group --build "$root" "$out/xkernel_${version}_all.deb"
