#!/usr/bin/env bash
# Invoked by compat-test.sh only inside its disposable container.
set -euo pipefail

module_gcc() {
    local config=$1 alignment selection=gcc fallback=gcc-12
    local flags=(-Werror)
    [[ -r $config ]] || return 1
    if grep -Fxq 'CONFIG_INIT_STACK_ALL_ZERO=y' "$config"; then
        flags+=(-ftrivial-auto-var-init=zero)
    fi
    alignment=$(sed -n 's/^CONFIG_FUNCTION_ALIGNMENT=\([0-9][0-9]*\)$/\1/p' "$config")
    if [[ -n $alignment && $alignment != 0 ]] && grep -Fxq 'CONFIG_CC_HAS_MIN_FUNCTION_ALIGNMENT=y' "$config"; then
        flags+=("-fmin-function-alignment=$alignment")
        fallback=gcc-14
    fi
    if ! gcc "${flags[@]}" -x c -c /dev/null -o /dev/null 2>/dev/null; then
        selection=$fallback
    fi
    if [[ $selection != gcc && ${2:-} == install ]]; then
        apt-get install -y --no-install-recommends "$selection" >&2 || return 1
        "$selection" "${flags[@]}" -x c -c /dev/null -o /dev/null || return 1
    fi
    printf '%s\n' "$selection"
}

if [[ ${1:-} == --module-compiler ]]; then
    module_gcc "${2:?Expected an installed kernel config}"
    exit
fi
arch=$1
[[ -e /.dockerenv && $(dpkg --print-architecture) == "$arch" ]]
cd /packages
sha256sum -c SHA256SUMS
shopt -s nullglob
images=(./linux-image-*.deb)
headers=(./linux-headers-*.deb)
[[ ${#images[@]} == 1 && ${#headers[@]} == 1 ]]
image=$(dpkg-deb -f "${images[0]}" Package)
release=${image#linux-image-}
header=$(dpkg-deb -f "${headers[0]}" Package)
version=$(dpkg-deb -f "${images[0]}" Version)
[[ "$image" == linux-image-* && "$header" == "linux-headers-$release" ]]
for pkg in "${images[0]}" "${headers[0]}"; do
    [[ $(dpkg-deb -f "$pkg" Architecture) == "$arch" && $(dpkg-deb -f "$pkg" Version) == "$version" ]]
done

export DEBIAN_FRONTEND=noninteractive
if [[ ${VENDOR_TARGET:-} == openkylin-* ]]; then
    case "$VENDOR_TARGET" in
      openkylin-2) pockets=(nile nile-security nile-updates nile-proposed nile.bedrock nile.bedrock-proposed); components='main cross pty' ;;
      openkylin-3) pockets=(huanghe huanghe-proposed); components=main ;;
      *) exit 2 ;;
    esac
    # Use all pockets selected for this generation of the vendor OCI image.
    vendor_list=$(mktemp --suffix=.list)
    chmod 644 "$vendor_list"
    export APT_CONFIG=/tmp/xxtx-vendor-apt.conf
    printf 'Dir::Etc::sourcelist "%s";\nDir::Etc::sourceparts "-";\nAcquire::https::CAInfo "/vendor-ca.crt";\nAcquire::Retries "2";\nAcquire::https::Timeout "15";\nAPT::Update::Error-Mode "any";\n' "$vendor_list" > "$APT_CONFIG"
    available=false
    for mirror in https://archive.build.openkylin.top/openkylin https://mirrors.dotsrc.org/openkylin https://mirrors.aliyun.com/openkylin; do
        : > "$vendor_list"
        for pocket in "${pockets[@]}"; do printf 'deb %s %s %s\n' "$mirror" "$pocket" "$components" >> "$vendor_list"; done
        if apt-get update -qq && apt-get install -y --download-only --no-install-recommends \
            build-essential busybox initramfs-tools kmod libelf-dev libssl-dev libxxhash0 zstd dkms; then
            available=true
            break
        fi
    done
    [[ $available == true ]]
else
    # Minimal base images may ship without public CA certificates. The supplied runner trust bundle
    # enables HTTPS from the first package-index request while apt still verifies the archive signature.
    if [[ -r /vendor-ca.crt ]] && grep -Eq '^ID="?ubuntu"?$' /etc/os-release; then
        for list in /etc/apt/sources.list /etc/apt/sources.list.d/*.sources /etc/apt/sources.list.d/*.list; do
            if [[ -f $list ]]; then
                sed -Ei 's#http://(([a-z0-9-]+\.)?(archive|security|ports)\.ubuntu\.com)/#https://\1/#g' "$list"
            fi
        done
        printf '%s\n' 'Acquire::https::CAInfo "/vendor-ca.crt";' > /etc/apt/apt.conf.d/99xxtx-ca
    fi
    printf '%s\n' 'Acquire::Retries "3";' 'Acquire::https::Timeout "30";' > /etc/apt/apt.conf.d/99xxtx-retries
    for attempt in 1 2 3; do
        if apt-get -o APT::Update::Error-Mode=any update -qq; then break; fi
        ((attempt < 3)) || exit 1
        sleep "$((attempt * 3))"
    done
fi
apt-get install -y --no-install-recommends build-essential busybox initramfs-tools kmod \
    libelf-dev libssl-dev libxxhash0 zstd
apt-get install -y --no-install-recommends "${images[0]}" "${headers[0]}"
for pkg in "$image" "$header"; do
    [[ $(dpkg-query -W -f='${Status} ${Version}' "$pkg") == "install ok installed $version" ]]
done
[[ -s "/boot/vmlinuz-$release" && -d "/lib/modules/$release/build" ]]
initrd="/boot/initrd.img-$release"
if [[ -s "$initrd" ]]; then action=-u; else action=-c; fi
update-initramfs "$action" -k "$release"
lsinitramfs "$initrd" > /tmp/initrd.contents
grep -Exq '(\./)?init' /tmp/initrd.contents

cd "$(mktemp -d)"
printf 'obj-m := compat_fixture.o\n' > Kbuild
cat > compat_fixture.c <<'C'
#include <linux/module.h>
static int __init fixture_init(void) { return 0; }
static void __exit fixture_exit(void) {}
module_init(fixture_init);
module_exit(fixture_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("XXTX external module compatibility check");
C
toolchain=()
if grep -Fxq 'CONFIG_CC_IS_CLANG=y' "/boot/config-$release"; then
    if [[ -e /packages/toolchain-provenance.json || -x /opt/xxtx-llvm/bin/clang ]]; then
        /opt/xxtx-llvm/bin/clang --version
        toolchain=(LLVM=/opt/xxtx-llvm/bin/)
    else
        apt-get install -y --no-install-recommends clang lld llvm
        toolchain=(LLVM=1)
    fi
else
    # Use the distribution compiler that honors both alignment and hardening in these headers.
    selected=$(module_gcc "/boot/config-$release" install)
    if [[ $selected != gcc ]]; then toolchain=("CC=$selected"); fi
fi
printf 'External module make options: %s\n' "${toolchain[*]:-distribution defaults}"
make -C "/lib/modules/$release/build" "${toolchain[@]}" M="$PWD" modules
check_module_identity() {
    local file=$1 vermagic
    vermagic=$(modinfo -F vermagic "$file")
    if [[ -z $vermagic && ${VENDOR_TARGET:-} == openkylin-2 ]]; then
        # The vendor kmod can return success with an empty field. Read the
        # exact same .modinfo value from the ELF and record how it was obtained.
        vermagic=$(LC_ALL=C readelf -p .modinfo "$file" | sed -n 's/^ *\[[^]]*\] *vermagic=//p')
        printf 'openKylin 2 kmod returned an empty vermagic; ELF .modinfo reports <%s>\n' "$vermagic"
    fi
    [[ ${vermagic%% *} == "$release" ]]
}
check_module_identity ./compat_fixture.ko

if [[ ${CHECK_DKMS:-false} == true ]]; then
    apt-get install -y --no-install-recommends dkms
    dkms_dir=/usr/src/xxtx-compat-1
    mkdir -p "$dkms_dir"
    cp Kbuild compat_fixture.c "$dkms_dir/"
    cat > "$dkms_dir/dkms.conf" <<'DKMS'
PACKAGE_NAME="xxtx-compat"
PACKAGE_VERSION="1"
BUILT_MODULE_NAME[0]="compat_fixture"
DEST_MODULE_LOCATION[0]="/updates/dkms"
AUTOINSTALL="no"
DKMS
    if (( ${#toolchain[@]} )); then
        # DKMS expands kernelver and dkms_tree when it reads this file.
        # shellcheck disable=SC2016
        printf 'MAKE[0]="make -C /lib/modules/${kernelver}/build M=${dkms_tree}/xxtx-compat/1/build %s modules"\n' "${toolchain[*]}" >> "$dkms_dir/dkms.conf"
    fi
    dkms add -m xxtx-compat -v 1
    dkms build -m xxtx-compat -v 1 -k "$release"
    dkms install -m xxtx-compat -v 1 -k "$release"
    dkms status -m xxtx-compat -v 1 -k "$release" | tee /tmp/dkms-status
    grep -Eq '(:|,)[[:space:]]+installed' /tmp/dkms-status
    if [[ ${VENDOR_TARGET:-} == openkylin-2 ]]; then
        # Some Nile kmod builds omit even the filename of a registered module.
        mapfile -t candidates < <(find "/lib/modules/$release/updates/dkms" -type f \
            \( -name compat_fixture.ko -o -name compat_fixture.ko.xz -o -name compat_fixture.ko.zst -o -name compat_fixture.ko.gz \))
        [[ ${#candidates[@]} == 1 ]]
        installed=${candidates[0]}
        printf 'DKMS registered and installed %s\n' "$installed"
    else
        installed=$(modinfo -k "$release" -F filename compat_fixture)
    fi
    [[ -f $installed && $installed == "/lib/modules/$release/"* ]]
    case "$installed" in
        *.xz) xz -dc "$installed" > /tmp/dkms-module.ko ;;
        *.zst) zstd -qdc "$installed" > /tmp/dkms-module.ko ;;
        *.gz) gzip -dc "$installed" > /tmp/dkms-module.ko ;;
        *.ko) cp "$installed" /tmp/dkms-module.ko ;;
        *) exit 1 ;;
    esac
    check_module_identity /tmp/dkms-module.ko
    dkms remove -m xxtx-compat -v 1 --all
    printf 'DKMS install and removal passed: %s\n' "$release"
fi

apt-get purge -y "$header" "$image"
[[ ! -e "/boot/vmlinuz-$release" && ! -e "$initrd" && ! -e "/lib/modules/$release/build" ]]
printf 'Install, initramfs, external module and purge passed: %s %s (%s)\n' "$image" "$version" "$arch"
