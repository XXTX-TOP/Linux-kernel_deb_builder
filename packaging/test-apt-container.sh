#!/usr/bin/env bash
# Container entry point, called only by the native signed-repository test.
set -euo pipefail
arch=$1 version=$2 release=$3 compiled=$4
[[ -e /.dockerenv && $(dpkg --print-architecture) == "$arch" ]]
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
meta=linux-xxtxtop-desktop
image=linux-image-$release
headers=linux-headers-$release
request="$meta:$arch=$version"

printf 'deb [arch=%s signed-by=/etc/apt/keyrings/xxtx.gpg] file:/srv/xxtx ./\n' "$arch" \
    > /etc/apt/sources.list.d/xxtx.list
apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 update
# Ensure a real initramfs generator is available when the image postinst runs.
apt-get -y --no-install-recommends install busybox initramfs-tools
apt-get --simulate --no-install-recommends install "$request" > /tmp/solver.plan
cat /tmp/solver.plan
for pkg in "$meta" "$image" "$headers" xkernel; do
    awk -v pkg="$pkg" -v arch="$arch" \
        '$1=="Inst" && ($2==pkg || $2==pkg ":" arch) {found=1} END {exit !found}' /tmp/solver.plan || {
            echo "Expected the APT solver to select $pkg" >&2
            exit 1
        }
done

# Supply only the metapackage. The image, headers and CLI must be obtained by APT.
apt-get -y --no-install-recommends install "$request"
check_installed() {
    local name=$1 expected=$2 expected_arch=$3
    local actual
    actual=$(dpkg-query -W -f='${db:Status-Status} ${Version} ${Architecture}' "$name")
    [[ "$actual" == "installed $expected $expected_arch" ]] || {
        echo "$name: expected $expected/$expected_arch, found $actual" >&2
        return 1
    }
}
check_installed "$meta" "$version" "$arch"
check_installed "$image" "$compiled" "$arch"
check_installed "$headers" "$compiled" "$arch"
check_installed xkernel "$version" all
[[ -s "/boot/vmlinuz-$release" && -d "/lib/modules/$release/build" ]]
/usr/sbin/xkernel list
/usr/sbin/xkernel check
apt-get -y purge "$meta" "$image" "$headers" xkernel
[[ ! -e "/boot/vmlinuz-$release" && ! -e "/lib/modules/$release/build" && ! -e /usr/sbin/xkernel ]]
printf 'Verified signed APT installation and removal for %s on %s\n' "$request" "$arch"
