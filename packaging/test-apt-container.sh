#!/usr/bin/env bash
# Container entry point, called only by the native signed-repository test.
set -euo pipefail
arch=$1 version=$2 release=$3 compiled=$4
source_uri=${5:-file:/srv/xxtx}
[[ -e /.dockerenv && $(dpkg --print-architecture) == "$arch" ]]
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
meta=linux-xxtxtop-desktop
image=linux-image-$release
headers=linux-headers-$release
request="$meta:$arch=$version"

# Distribution mirrors can replace a package between apt update and download.
install_packages() {
    if ! apt-get -y --download-only --no-install-recommends -o Acquire::Retries=3 install "$@"; then
        apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 -o Acquire::http::No-Cache=true update
    fi
    apt-get -y --no-install-recommends -o Acquire::Retries=3 install "$@"
}

if [[ "$source_uri" != file:/srv/xxtx ]]; then
    if [[ $source_uri == mirror+https://* ]]; then
        [[ $source_uri =~ ^mirror\+https://[a-z0-9-]+\.github\.io/[a-zA-Z0-9_.-]+/apt/mirrors\.txt$ ]]
    else
        [[ "$source_uri" =~ ^https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/releases/(latest/download|download/kernel-v[0-9.]+-r[0-9]+)$ ]]
    fi
    # The slim base image can lack a CA store. Bootstrap it from the distribution's signed archive.
    apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 update
    install_packages ca-certificates
fi
apt_uri="${source_uri%/}/"
if [[ $source_uri == mirror+https://* ]]; then apt_uri=$source_uri; fi
printf 'deb [arch=%s signed-by=/etc/apt/keyrings/xxtx.gpg] %s ./\n' "$arch" "$apt_uri" \
    > /etc/apt/sources.list.d/xxtx.list
apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 update
# Ensure a real initramfs generator is available when the image postinst runs.
install_packages busybox initramfs-tools
apt-get --simulate --no-install-recommends install "$request" > /tmp/solver.plan
cat /tmp/solver.plan
for pkg in "$meta" "$image" "$headers" xkernel; do
    awk -v pkg="$pkg" -v arch="$arch" \
        '$1=="Inst" && ($2==pkg || $2==pkg ":" arch) {found=1} END {exit !found}' /tmp/solver.plan || {
            echo "Expected the APT solver to select $pkg" >&2
            exit 1
        }
done

if [[ "$source_uri" != file:/srv/xxtx ]]; then
    (
        cd /var/cache/apt/archives
        apt-get -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/xxtx.list -o Dir::Etc::sourceparts=- \
            -o Acquire::Retries=3 download "$request" "$image:$arch=$compiled" "$headers:$arch=$compiled" "xkernel=$version"
        for deb in "${meta}_${version}_${arch}.deb" "${image}_${compiled}_${arch}.deb" \
                   "${headers}_${compiled}_${arch}.deb" "xkernel_${version}_all.deb"; do
            hash=$(sha256sum -- "$deb")
            grep -Fxq "$hash" /srv/xxtx/SHA256SUMS
        done
    )
fi

# Supply only the metapackage. The image, headers and CLI must be obtained by APT.
install_packages "$request"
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
