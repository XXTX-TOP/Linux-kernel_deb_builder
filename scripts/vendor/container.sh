#!/usr/bin/env bash
# Run in a pinned vendor container. The mounted output is the only writable host path.
set -euo pipefail
target=${DISTRIBUTION:?} arch=${ARCH:?} operation=${OPERATION:?}
: "${IMAGE:?missing immutable vendor image reference}"
case "$operation" in inspect|build) ;; *) exit 2;; esac
[[ $(dpkg --print-architecture) == "$arch" ]]
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
# shellcheck disable=SC1091
. /etc/os-release
[[ ${ID,,} == "$EXPECTED_OS" && ${VERSION_ID%%.*} == "$EXPECTED_MAJOR" ]] || { echo "Unexpected userland $ID / $VERSION_ID" >&2; exit 2; }
out=/result
cp /etc/os-release "$out/os-release"
case "$target" in
    openkylin-2|openkylin-3)
        # Pockets match the actual default sources in the pinned vendor OCI image.
        mirrors=(https://archive.build.openkylin.top/openkylin https://mirrors.dotsrc.org/openkylin https://mirrors.aliyun.com/openkylin)
        if [[ "$target" == openkylin-3 ]]; then
            suites=(huanghe huanghe-proposed); components=main
        else
            suites=(nile nile-security nile-updates nile-proposed nile.bedrock nile.bedrock-proposed); components='main cross pty'
        fi
        origin='openKylin' ;;
    deepin-25|deepin-23)
        if [[ "$target" == deepin-25 ]]; then uri=https://community-packages.deepin.com/deepin/beige; suite=crimson
        else uri=https://community-packages.deepin.com/beige; suite=beige; fi
        mirrors=("$uri"); suites=("$suite"); components='main community commercial'; origin='Linux Deepin' ;;
    *) exit 2 ;;
esac
work=$(mktemp -d /var/tmp/vendor-build.XXXXXXXX)
chmod 755 "$work"
mkdir -p "$work/lists/partial" "$work/source" "$work/bin"
# APT uses the trust store provided by the immutable vendor image. Set a private source
# list so that other preconfigured mirrors, preferences and unsigned entries cannot participate.
export APT_CONFIG="$work/apt.conf"
cat > "$APT_CONFIG" <<EOF
Dir::Etc::sourcelist "$work/vendor.list";
Dir::Etc::sourceparts "-";
Dir::State::lists "$work/lists";
Dir::Etc::preferences "$work/preferences";
Dir::Etc::preferencesparts "-";
Acquire::Retries "1";
Acquire::https::Timeout "15";
Acquire::https::CAInfo "/vendor-ca.crt";
Acquire::AllowInsecureRepositories "false";
Acquire::AllowDowngradeToInsecureRepositories "false";
APT::Get::AllowUnauthenticated "false";
APT::Update::Error-Mode "any";
EOF
keys=()
shopt -s nullglob
for key in /usr/share/keyrings/"$EXPECTED_OS"-archive-keyring.gpg /usr/share/keyrings/"$EXPECTED_OS"-keyring.gpg \
           /etc/apt/trusted.gpg.d/"$EXPECTED_OS"*.gpg /etc/apt/trusted.gpg.d/"$EXPECTED_OS"*.asc; do
    case "$key" in *removed*|*revoked*|*app-store*) continue;; esac
    [[ -s $key ]] && keys+=("$key")
done
if (( ! ${#keys[@]} )); then
    for key in /etc/apt/trusted.gpg /etc/apt/trusted.gpg.d/*.gpg /etc/apt/trusted.gpg.d/*.asc; do
        [[ -s $key ]] && keys+=("$key")
    done
fi
(( ${#keys[@]} > 0 )) || { echo 'No archive keyring found in the pinned image' >&2; exit 1; }
touch "$work/preferences"
keylist=$(IFS=,; echo "${keys[*]}")
have_indexes=false
for uri in "${mirrors[@]}"; do
    : > "$work/vendor.list"
    for pocket in "${suites[@]}"; do
        for type in deb deb-src; do
            printf '%s [signed-by=%s] %s %s %s\n' "$type" "$keylist" "$uri" "$pocket" "$components" >> "$work/vendor.list"
        done
    done
    cp "$work/vendor.list" "$out/sources.list"
    if apt-get -o Debug::Acquire::gpgv=true update >> "$out/apt-update.log" 2>&1; then have_indexes=true; break; fi
    tail -15 "$out/apt-update.log"
    # Each mirror must authenticate its own complete set of metadata.
    find "$work/lists" -maxdepth 1 -type f ! -name lock -delete
done
[[ "$have_indexes" == true ]]
apt-get install -y --no-install-recommends python3 jq gpgv
mkdir "$out/releases"
verification_keys=()
for key in "${keys[@]}"; do
    if [[ $key == *.asc ]]; then
        if ! command -v gpg >/dev/null; then apt-get install -y --no-install-recommends gpg; fi
        dest="$work/$(basename "$key").gpg"
        gpg --batch --output "$dest" --dearmor "$key"
        key=$dest
    fi
    verification_keys+=(--keyring "$key")
done
signed=("$work"/lists/*_InRelease)
(( ${#signed[@]} == ${#suites[@]} ))
for metadata in "${signed[@]}"; do
    grep -Fxq "Origin: $origin" "$metadata"
    # Older vendor images can lack a newer co-signer during a key rotation. Like
    # APT, require a valid signature from an image-trusted key on this exact file.
    if ! gpgv "${verification_keys[@]}" --status-fd 1 "$metadata" > "$work/signature"; then
        grep -q '^\[GNUPG:\] NO_PUBKEY ' "$work/signature"
        ! grep -Eq '^\[GNUPG:\] (BADSIG|EXPSIG|EXPKEYSIG|REVKEYSIG|FAILURE|NODATA|ERROR) ' "$work/signature" || exit 1
        awk '$2=="ERRSIG" && $8!=9 {exit 1}' "$work/signature"
    fi
    grep -q '^\[GNUPG:\] VALIDSIG ' "$work/signature"
    cat "$work/signature" >> "$out/archive-signers.log"
    cp "$metadata" "$out/releases/"
done
cd "$work/bin"
record="$out/vendor.json"
python3 /project/scripts/vendor/records.py select "$record" "$target" "$arch"
jq --arg id "$target" --arg arch "$arch" --arg image "$IMAGE" --arg userland "$VERSION_ID" --arg intended "$TARGET_RELEASE" --arg sha "$BUILD_SHA" \
    '. + {schema_version:1,distribution:$id,channel:("vendor-"+$id),architecture:$arch,image:$image,userland_version:$userland,target_release:$intended,build_commit:$sha}' \
    "$record" > "$work/record"
cp "$work/record" "$record"
image=$(jq -er .binary "$record"); version=$(jq -er .binary_version "$record"); kernel=$(jq -er .kernelrelease "$record")
src=$(jq -er .source_package "$record"); rev=$(jq -er .source_version "$record")
download_binary() {
    local package=$1 archive_hash relative root location path
    if apt-get download "$package=$version"; then return; fi
    location=$(python3 /project/scripts/vendor/records.py binary-location "$record" "$package" "$version") || return 1
    IFS=$'\t' read -r relative archive_hash <<< "$location"
    for root in "${mirrors[@]}"; do
        for path in "$relative" "${relative/pool\/_new\//pool\/}"; do
            if /usr/lib/apt/apt-helper download-file "$root/$path" "$work/retry.deb" "SHA256:$archive_hash"; then
                mv "$work/retry.deb" "${relative##*/}"
                return 0
            fi
        done
    done
    return 1
}
download_binary "$image"
debs=("$work/bin"/*.deb); [[ ${#debs[@]} == 1 ]]
echo "$(jq -er .binary_sha256 "$record")  ${debs[0]}" | sha256sum -c -
[[ $(dpkg-deb -f "${debs[0]}" Architecture) == "$arch" && $(dpkg-deb -f "${debs[0]}" Version) == "$version" ]]
dpkg-deb -f "${debs[0]}" > "$out/vendor-binary.control"
get_config() { dpkg-deb --fsys-tarfile "$1" | tar -xOf - "./boot/config-$kernel" > "$work/kernel.config"; }
if ! get_config "${debs[0]}"; then
    # Ubuntu-derived kernels may put /boot/config in their companion modules package.
    mkdir modules
    (cd modules && download_binary "linux-modules-$kernel")
    files=(modules/*.deb); [[ ${#files[@]} == 1 && $(dpkg-deb -f "${files[0]}" Architecture) == "$arch" ]]
    get_config "${files[0]}"
fi
grep -q '^CONFIG_' "$work/kernel.config"
cp "$work/kernel.config" "$out/kernel.config"
(cd "$out" && sha256sum kernel.config > kernel.config.sha256)
python3 /project/scripts/vendor/records.py source "$record"
if [[ $(jq -r '.source_files|length' "$record") == 0 ]]; then
    echo "No signed Sources entry for exact vendor source $src=$rev. Binary and configuration evidence retained." >&2
    [[ $operation == inspect ]] && exit 0
    exit 1
fi
cd "$work/source"
args=(--only-source --download-only)
if [[ "$operation" == inspect ]]; then args+=(--dsc-only); fi
if ! apt-get source "${args[@]}" "$src=$rev"; then
    [[ $target == openkylin-* ]] || exit 1
    # Some vendor mirrors publish signed Sources listings without the source files.
    # Fetch the same bytes from the official build service, using the indexed digests.
    while IFS=$'\t' read -r file hash; do
        if [[ "$operation" == inspect && $file != *.dsc ]]; then continue; fi
        rm -f -- "$file"
        source_url=$(python3 /project/scripts/vendor/records.py source-url "$record" "$file")
        /usr/lib/apt/apt-helper download-file "$source_url" "$file" "SHA256:$hash"
    done < <(jq -r '.source_files|to_entries[]|[.key,.value.sha256]|@tsv' "$record")
fi
python3 /project/scripts/vendor/records.py verify "$record" "$operation" "$PWD"
dsc=(*.dsc); [[ ${#dsc[@]} == 1 ]]; cp "${dsc[0]}" "$out/"
if [[ "$operation" == inspect ]]; then exit 0; fi
if [[ $target == openkylin-* ]]; then
    # These signed archives and their exact suites are recorded in the original
    # native build logs of 7.0.0-4.0ok1 and 6.6.0-27.0ok3, respectively.
    official=https://archive.build.openkylin.top/OTHER/Internal-mirror
    if [[ $target == openkylin-3 ]]; then
        suites=(huanghe); buildroots=("$official/repack7/baseok0")
    else
        suites=(nile); buildroots=("$official/repack6/baseok0")
        if [[ $arch == amd64 ]]; then buildroots+=("$official/amd64-stage0"); fi
    fi
    archive_signer_fingerprint=09FFC10EA273DD29A986B1108B313CEAFF592D96
    : > "$work/build-archives.list"
    for uri in "${buildroots[@]}"; do
        printf 'deb [signed-by=%s,%s] %s %s main\n' "$keylist" "$archive_signer_fingerprint" "$uri" "${suites[0]}" >> "$work/build-archives.list"
    done
    # The build farm uses the supplemental repack to fill missing dependencies.
    # Its "-ok0" versions can sort above the main archive's tested version set.
    printf 'Package: *\nPin: release o=apt-archive\nPin-Priority: 100\n' > "$work/preferences"
    # Refresh the build farm's supplemental archives only. The exact distribution
    # indexes used for binary/source selection above are already authenticated.
    apt-get -o "Dir::Etc::sourcelist=$work/build-archives.list" -o APT::Get::List-Cleanup=false \
        -o Acquire::Retries=3 -o Acquire::https::Timeout=30 update
    cat "$work/build-archives.list" >> "$work/vendor.list"
    apt-cache policy binutils binutils-common libiberty-dev gcc clang-21 > "$out/toolchain-policy.txt"
    cp "$work/preferences" "$out/build-preferences"
    cp "$work/vendor.list" "$out/build-sources.list"
    for metadata in "$work"/lists/*Internal-mirror*_InRelease; do
        grep -Fxq 'Origin: apt-archive' "$metadata"
        gpgv "${verification_keys[@]}" --status-fd 1 "$metadata" > "$work/build-signature"
        grep -Fq "[GNUPG:] VALIDSIG $archive_signer_fingerprint " "$work/build-signature"
        cat "$work/build-signature" >> "$out/archive-signers.log"
        cp "$metadata" "$out/releases/"
    done
fi
apt-get build-dep --arch-only --only-source -y "$src=$rev" 2>&1 | tee "$out/build-dependencies.log"
apt-get install -y --no-install-recommends build-essential fakeroot dpkg-dev
useradd -m vendorbuilder
chown vendorbuilder "$work/source"
runuser -u vendorbuilder -- dpkg-source -x "${dsc[0]}" tree
cd tree
[[ $(dpkg-parsechangelog -S Source) == "$src" && $(dpkg-parsechangelog -S Version) == "$rev" && -f debian/rules ]]
parallel=$(nproc); if ((parallel > 4)); then parallel=4; fi
runuser -u vendorbuilder -- env "DEB_BUILD_OPTIONS=parallel=$parallel" dpkg-buildpackage -B -us -uc "-j$parallel"
cd ..
built=(*.deb); (( ${#built[@]} > 0 ))
mkdir "$out/packages"
kernel_found=false
for deb in "${built[@]}"; do
    name=$(dpkg-deb -f "$deb" Package)
    if [[ "$name" == "$image" ]]; then
        [[ $(dpkg-deb -f "$deb" Architecture) == "$arch" && $(dpkg-deb -f "$deb" Version) == "$version" ]]
        kernel_found=true
    fi
    cp "$deb" "$out/packages/"
done
[[ "$kernel_found" == true ]]
cp -- ./*.changes ./*.buildinfo "$out/"
(cd "$out" && sha256sum packages/*.deb > rebuilt.SHA256SUMS)
