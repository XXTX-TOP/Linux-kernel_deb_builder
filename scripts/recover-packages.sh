#!/usr/bin/env bash
# Verify and recover packages only from the selected trusted build run.
set -euo pipefail
[[ $# == 6 ]] || { echo "Usage: $0 RUN_ID VERSION ARCH PROFILE raw|diagnostics OUTPUT" >&2; exit 2; }
run_id=$1 version=$2 arch=$3 profile=$4 source=$5
out=$(realpath -m "$6")
scripts=$(cd "$(dirname "$0")" && pwd)
[[ "$run_id" =~ ^[1-9][0-9]*$ && "$version" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?(-rc[0-9]+)?$ ]]
[[ "$arch" == amd64 || "$arch" == arm64 ]]
[[ "$profile" == generic || "$profile" == minimal ]]
[[ $(dpkg --print-architecture) == "$arch" && ! -e "$out" ]]
repo=${GITHUB_REPOSITORY:?}
api="repos/$repo"
case "$source" in
    raw) name="raw-linux-$version-$arch-$profile" ;;
    diagnostics) name="diagnostics-$version-$arch-$profile" ;;
    *) exit 2 ;;
esac
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
gh api "$api" > repository.json
branch=$(jq -er .default_branch repository.json)
repo_id=$(jq -er .id repository.json)
workflow_id=$(gh api "$api/actions/workflows/build.yml" --jq .id)
gh api "$api/actions/runs/$run_id" > run.json
jq -e --arg branch "$branch" --argjson repo "$repo_id" --argjson workflow "$workflow_id" --argjson run "$run_id" '
    .id==$run and .repository.id==$repo and .head_repository.id==$repo and
    .head_branch==$branch and .workflow_id==$workflow and .path==".github/workflows/build.yml" and
    (.event=="push" or .event=="schedule" or .event=="workflow_dispatch")
' run.json >/dev/null
sha=$(jq -er '.head_sha | select(test("^[0-9a-f]{40}$"))' run.json)
revision=$(jq -er .run_number run.json)
deb_version="${version/-rc/~rc}-$revision"
legacy_name=''
if [[ "$source" == diagnostics && "$profile" == generic ]]; then legacy_name="diagnostics-$version-$arch"; fi
gh api --paginate --slurp "$api/actions/runs/$run_id/artifacts?per_page=100" \
  | jq -e --arg name "$name" --arg legacy "$legacy_name" '
      [.[].artifacts[] | select(.expired==false)] as $all |
      [$all[] | select(.name==$name)] |
      if length==0 and $legacy!="" then [$all[] | select(.name==$legacy)] else . end |
      if length==1 then first else error("Missing or ambiguous artifact") end' > artifact.json
artifact_id=$(jq -er .id artifact.json)
digest=$(jq -er '.digest | select(test("^sha256:[a-f0-9]{64}$"))' artifact.json)
gh api "$api/actions/artifacts/$artifact_id/zip" > artifact.zip
printf '%s  artifact.zip\n' "${digest#sha256:}" | sha256sum --check --strict
python3 "$scripts/recover-archive.py" zip artifact.zip extracted
selected=$(jq -er .name artifact.json)
if [[ -n "$legacy_name" && "$selected" == "$legacy_name" ]]; then
    folder=$(python3 "$scripts/recover-archive.py" legacy-debs "$PWD/extracted" "$deb_version" "$arch")
else
    folder=$(python3 "$scripts/recover-archive.py" verify "$PWD/extracted")
fi
mkdir packages
shopt -s nullglob
# Keep any completed package. Repackage a staged directory only when its
# binary package is missing, never overwrite the original uploaded binary.
for file in "$folder"/*.deb; do cp -- "$file" packages/; done
if [[ "$source" == raw ]]; then
    compile_sha=$sha
    if [[ -f "$folder/reused-from.txt" ]]; then
        tag=$(<"$folder/reused-from.txt")
        [[ "$tag" == "kernel-v$version-r"* && "${tag##*-r}" =~ ^[1-9][0-9]*$ && "$tag" == "kernel-v$version-r${tag##*-r}" ]]
        mkdir signed
        gh release download "$tag" --repo "$repo" --dir signed -p SHA256SUMS -p SHA256SUMS.sig
        gpg --batch --output signed/key.gpg --dearmor "$scripts/../keys/release.asc"
        gpgv --keyring "$PWD/signed/key.gpg" signed/SHA256SUMS.sig signed/SHA256SUMS
        meta="linux-xxtxtop-desktop_${version}-${tag##*-r}_${arch}.deb"
        awk -v meta="$meta" 'NF==2 && length($1)==64 && $2==meta {found=1} END {exit !found}' signed/SHA256SUMS
        for file in "$folder"/*.deb "$folder/build-info.json"; do
            hash=$(sha256sum -- "$file")
            asset=${file##*/}
            if [[ "$asset" == build-info.json ]]; then asset="build-info-$arch.json"; fi
            grep -Fxq -- "${hash%% *}  $asset" signed/SHA256SUMS
        done
        deb_version=$(jq -er .deb_version "$folder/build-info.json")
        compile_sha=$(jq -er '.commit | select(test("^[0-9a-f]{40}$"))' "$folder/build-info.json")
        [[ "${deb_version##*-}" =~ ^[1-9][0-9]*$ && "$deb_version" == "$version-${deb_version##*-}" ]]
    fi
    jq -e --arg sha "$compile_sha" --arg arch "$arch" --arg profile "$profile" \
        --arg version "$version" --arg deb "$deb_version" '
        .commit==$sha and .arch==$arch and (.profile // "generic")==$profile and
        .version==$version and .deb_version==$deb' "$folder/build-info.json" >/dev/null
elif [[ "$selected" == "$name" && -f "$folder/package-staging.tar.zst" ]]; then
    zstd -dc "$folder/package-staging.tar.zst" | python3 "$scripts/recover-archive.py" staging staging
    for dir in staging/debian/linux-*; do
        [[ -f "$dir/DEBIAN/control" ]] || continue
        pkg=$(basename "$dir")
        [[ "$pkg" == linux-libc-dev || "$pkg" == linux-image-* || "$pkg" == linux-headers-* ]]
        path="packages/${pkg}_${deb_version}_${arch}.deb"
        if [[ ! -f "$path" ]]; then
            dpkg-deb --root-owner-group --build "$dir" "$path"
        fi
    done
fi
images=(packages/linux-image-*.deb)
[[ ${#images[@]} == 1 ]] || { echo "Recovery needs a complete image package or staging directory" >&2; exit 1; }
package_name=$(dpkg-deb -f "${images[0]}" Package)
release=${package_name#linux-image-}
[[ "$release" =~ ^[0-9][a-zA-Z0-9.+_-]+$ ]]
if [[ "$source" == raw ]]; then [[ $(jq -er .kernelrelease "$folder/build-info.json") == "$release" ]]; fi
bash "$scripts/check-packages.sh" "$PWD/packages" "$release" "$arch" "$deb_version"
bash "$scripts/boot-test.sh" "${images[0]}" "$release" "$PWD/packages/boot.log"
jq -n --argjson run "$run_id" --argjson artifact "$artifact_id" --arg digest "$digest" --arg sha "$sha" \
  --arg arch "$arch" --arg profile "$profile" --arg version "$version" --arg release "$release" --arg source "$source" \
  '{source_run:$run,artifact_id:$artifact,artifact_digest:$digest,commit:$sha,upstream_version:$version,
    arch:$arch,profile:$profile,kernelrelease:$release,recovery_source:$source,qemu_boot_passed:true}' > packages/recovery.json
(cd packages && sha256sum -- *.deb boot.log recovery.json > SHA256SUMS)
bash "$scripts/compat-test.sh" "$PWD/packages"
mkdir -p "$(dirname "$out")"
mv packages "$out"
