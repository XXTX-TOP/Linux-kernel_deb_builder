#!/usr/bin/env bash
set -euo pipefail
stage=$1 out=$2 release=$3 arch=$4 revision=$5
case "$arch" in amd64) machine=x86_64 ;; arm64) machine=aarch64 ;; *) exit 2 ;; esac
base="kernel-xxtxtop-$release"
version=$(jq -er .version "$out/input.json")
version=${version/-rc/~rc}
top="$stage/rpmbuild"
mkdir -p "$top"/{SOURCES,SPECS,BUILD,RPMS,SRPMS,BUILDROOT} "$out/rpm"
spec="$top/SPECS/kernel.spec"
cat > "$spec" <<SPEC
%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none
Name: $base
Version: $version
Release: $revision
Summary: XXTX Linux kernel $release
License: GPL-2.0-only
URL: https://github.com/XXTX-TOP/Linux-kernel_deb_builder
Provides: kernel-xxtxtop = %{version}-%{release}
Requires(post): kmod
Requires(post): dracut
AutoReqProv: no

%description
Linux kernel and modules for $release from the authenticated project build.

%package devel
Summary: Build headers for XXTX kernel $release
Provides: kernel-xxtxtop-devel = %{version}-%{release}
Requires: %{name} = %{version}-%{release}
AutoReqProv: no

%description devel
Headers and host tools for external modules matching $release.

%install
mkdir -p %{buildroot}
cp -a "$stage/image/." %{buildroot}/
cp -a "$stage/headers/." %{buildroot}/

%post
depmod -a "$release" || exit 1
dracut --force --no-hostonly "/boot/initramfs-$release.img" "$release" || exit 1
if [ -x /usr/bin/kernel-install ] && [ -d /boot/loader/entries ]; then
    /usr/bin/kernel-install add "$release" "/boot/vmlinuz-$release" "/boot/initramfs-$release.img" || exit 1
fi

%preun
if [ "\$1" = 0 ]; then
    if [ -x /usr/bin/kernel-install ] && [ -d /boot/loader/entries ]; then /usr/bin/kernel-install remove "$release" || exit 1; fi
    rm -f "/boot/initramfs-$release.img"
fi

%files -f $top/image.files
%files devel -f $top/headers.files
SPEC
# Own only versioned outputs. The headers own the external module build link.
(cd "$stage/image" && find boot usr -type f -o -type l | sed 's@^@/@' | sort) > "$top/image.files"
printf '/usr/src/linux-headers-%s\n/usr/lib/modules/%s/build\n' "$release" "$release" > "$top/headers.files"
rpmbuild -bb --target "$machine" --define "_topdir $top" "$spec"
cp "$top/RPMS/$machine/"*.rpm "$out/rpm/"
createrepo_c "$out/rpm"
