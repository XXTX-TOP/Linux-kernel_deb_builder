#!/usr/bin/env bash
# Materialize one independently verified native kernel and its provenance.
set -euo pipefail
ref=$1 arch=$2 out=$3 profile=${4:-generic}
scripts=$(cd "$(dirname "$0")" && pwd)
key="$scripts/../keys/release.asc"
repo=${GITHUB_REPOSITORY:?}
api="repos/$repo"
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
case "$profile" in generic|balanced|minimal) ;; *) exit 2 ;; esac
[[ $(dpkg --print-architecture) == "$arch" ]]
mkdir "$out"
cd "$out"
dest=$PWD
shopt -s nullglob

signed_manifest() {
    local tag=$1 directory=$2
    gh release view "$tag" --repo "$repo" --json tagName,isDraft,isPrerelease |
        jq -e --arg tag "$tag" '.tagName==$tag and (.isDraft or .isPrerelease | not)' >/dev/null
    gh release download "$tag" --repo "$repo" --dir "$directory" -p SHA256SUMS -p SHA256SUMS.sig
    gpg --batch --output "$directory/key.gpg" --dearmor "$key"
    gpgv --keyring "$directory/key.gpg" "$directory/SHA256SUMS.sig" "$directory/SHA256SUMS"
}

signed_file() {
    local manifest=$1 file=$2 name=$3 hash
    hash=$(sha256sum -- "$file")
    grep -Fxq -- "${hash%% *}  $name" "$manifest"
}

if [[ "$ref" =~ ^run:([1-9][0-9]*)$ ]]; then
    run=${BASH_REMATCH[1]}
    bash "$scripts/trusted-artifact.sh" run "$run" > run.json
    jq -e '.status=="completed" and .conclusion=="success"' run.json >/dev/null
    sha=$(jq -er .head_sha run.json)
    gh api --paginate --slurp "$api/actions/runs/$run/artifacts?per_page=100" > pages.json
    python3 "$scripts/bench-input.py" artifact "$arch" "$profile" pages.json > artifact.json
    id=$(jq -er .id artifact.json)
    digest=$(jq -er .digest artifact.json)
    name=$(jq -er .name artifact.json)
    bash "$scripts/trusted-artifact.sh" unzip "$id" "$digest" extracted
    folder=$(python3 "$scripts/recover-archive.py" verify "$PWD/extracted")
    info="$folder/build-info.json"
    version=$(jq -er .version "$info")
    suffix=''
    if [[ "$profile" != generic ]]; then suffix="-$profile"; fi
    [[ "$name" == "linux-$version-$arch$suffix" ]]
    gh api --paginate --slurp "$api/actions/runs/$run/jobs?filter=all&per_page=100" |
        python3 "$scripts/bench-input.py" job "$version" "$arch" "$sha"
    jq -e --arg sha "$sha" '.tested_commit==$sha' "$info" >/dev/null
    deb_version=$(jq -er .deb_version "$info")
    if [[ -f "$folder/reused-from.txt" ]]; then
        tag=$(<"$folder/reused-from.txt")
        [[ "$tag" =~ ^kernel-v([0-9]+\.[0-9]+(\.[0-9]+)?)-r[1-9][0-9]*$ && "${BASH_REMATCH[1]}" == "$version" ]]
        mkdir signed
        signed_manifest "$tag" "$dest/signed"
        asset="build-info-$arch.json"
        gh release download "$tag" --repo "$repo" --dir signed -p "$asset"
        signed_file signed/SHA256SUMS "signed/$asset" "$asset"
        jq -e --slurpfile signed "signed/$asset" '
            def identity: [.arch,.profile,.version,.kernelrelease,.deb_version,.commit,.compiler,.source,.upstream_signer];
            identity == ($signed[0] | identity)' "$info" >/dev/null
        for pkg in "$folder"/linux-{image,headers}-*.deb; do
            signed_file signed/SHA256SUMS "$pkg" "${pkg##*/}"
        done
    else
        revision=$(jq -er .run_number run.json)
        jq -e --arg sha "$sha" --arg deb "${version/-rc/~rc}-$revision" \
            '.commit==$sha and .deb_version==$deb' "$info" >/dev/null
    fi
    for file in boot.log compatibility.log kernel.config; do cp "$folder/$file" .; done
    url="https://github.com/$repo/actions/runs/$run/artifacts/$id"
else
    [[ "$ref" =~ ^kernel-v([0-9]+\.[0-9]+(\.[0-9]+)?)-r([1-9][0-9]*)$ ]]
    version=${BASH_REMATCH[1]} revision=${BASH_REMATCH[3]}
    [[ "$profile" == generic ]]
    folder="$dest/packages"
    mkdir "$folder"
    signed_manifest "$ref" "$dest"
    meta="linux-xxtxtop-desktop_${version}-${revision}_${arch}.deb"
    info="build-info-$arch.json"
    gh release download "$ref" --repo "$repo" -p "$meta" -p "$info" \
        -p "boot-$arch.log" -p "compatibility-$arch.log" -p "kernel-$arch.config"
    gh release download "$ref" --repo "$repo" --dir "$folder" \
        -p "linux-image-*_${arch}.deb" -p "linux-headers-*_${arch}.deb"
    for file in "$info" "$meta" "boot-$arch.log" "compatibility-$arch.log" "kernel-$arch.config" "$folder"/*.deb; do
        signed_file SHA256SUMS "$file" "${file##*/}"
    done
    mv "boot-$arch.log" boot.log
    mv "compatibility-$arch.log" compatibility.log
    mv "kernel-$arch.config" kernel.config
    [[ $(dpkg-deb -f "$meta" Package) == linux-xxtxtop-desktop && $(dpkg-deb -f "$meta" Version) == "$version-$revision" &&
       $(dpkg-deb -f "$meta" Architecture) == "$arch" ]]
    tested=$(git -C "$scripts" rev-parse --verify "refs/tags/$ref^{commit}")
    jq -e --arg sha "$tested" '.tested_commit==$sha' "$info" >/dev/null
    deb_version=$(jq -er .deb_version "$info")
    krel=$(jq -er .kernelrelease "$info")
    depends=$(dpkg-deb -f "$meta" Depends)
    for kind in image headers; do
        tr ',' '\n' <<< "$depends" | sed 's/^ *//;s/ *$//' | grep -Fxq "linux-$kind-$krel (= $deb_version)"
    done
    sum=$(sha256sum SHA256SUMS)
    digest="sha256:${sum%% *}"
    url="https://github.com/$repo/releases/tag/$ref"
fi

/usr/bin/python3 -m jsonschema --instance "$info" "$scripts/../schemas/build-info.schema.json"
python3 "$scripts/bench-input.py" verify "$version" "$arch" "$profile" "$ref" "$repo" "$digest" "$url" "$info"
release=$(jq -er .kernelrelease input.json)
bash "$scripts/check-packages.sh" "$folder" "$release" "$arch" "$deb_version"
images=("$folder"/linux-image-*.deb)
[[ ${#images[@]} == 1 ]]
dpkg-deb --fsys-tarfile "${images[0]}" | tar -xf - -O "./boot/vmlinuz-$release" > kernel
if [[ "$arch" == arm64 ]] && gzip -t kernel 2>/dev/null; then
    mv kernel kernel.gz
    gzip -d kernel.gz
fi
# Let other read-only validation suites reuse exactly the authenticated binaries.
if [[ -n ${LAB_BUNDLE_DIR:-} ]]; then
    [[ $LAB_BUNDLE_DIR == /* && ! -e $LAB_BUNDLE_DIR ]]
    mkdir "$LAB_BUNDLE_DIR"
    cp "$folder"/linux-{image,headers}-*.deb kernel.config "$LAB_BUNDLE_DIR/"
    cp input.json "$LAB_BUNDLE_DIR/build-info.json"
    (cd "$LAB_BUNDLE_DIR" && sha256sum -- * > SHA256SUMS)
fi
