#!/usr/bin/env bash
set -euo pipefail
mkdir -p /etc/portage/repos.conf
cat > /etc/portage/repos.conf/xxtx.conf <<'CONF'
[xxtx]
location = /var/db/repos/xxtx
masters = gentoo
auto-sync = no
CONF
pkg="=sys-kernel/xxtx-kernel-bin-$VERSION"
file="/var/db/repos/xxtx/sys-kernel/xxtx-kernel-bin/$EBUILD_FILE"
keyword=$(portageq envvar ARCH)
export ACCEPT_KEYWORDS="~$keyword"
ebuild "$file" manifest
emerge --oneshot --usepkg=n "$pkg"
portageq has_version / "$pkg"
test -s "/boot/vmlinuz-$RELEASE"
test -s "/lib/modules/$RELEASE/modules.dep.bin"
emerge --unmerge "$pkg"
test ! -e "/boot/vmlinuz-$RELEASE"
