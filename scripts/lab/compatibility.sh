#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
bundle=$(realpath "$1") out=$(realpath -m "$2")
mkdir -p "$out"
release=$(jq -er .kernelrelease "$bundle/build-info.json")
version=$(jq -er .deb_version "$bundle/build-info.json")
mapfile -t distributions < "$repo/scripts/lab/distributions.txt"
run_distribution() {
    local distro=$1 display=$2 expected_id=$3
    local label log start status detail image rc actual_id digest
    label=${distro//[^a-zA-Z0-9.-]/-}
    log="$out/$label.log"
    start=$SECONDS
    status=PASS detail=''
    if docker pull --platform "linux/$ARCH" "$distro" > "$log" 2>&1; then
        image=$(docker image inspect --format '{{.Id}}' "$distro")
        digest=$(docker image inspect --format '{{join .RepoDigests ","}}' "$distro")
        printf 'Testing %s (%s) on %s\n' "$distro" "$image" "$ARCH" >> "$log"
        printf 'Registry digest %s\n' "$digest" >> "$log"
        if [[ $(docker image inspect --format '{{.Architecture}}' "$image") != "$ARCH" ]]; then
            printf '%s\tERROR\t%s\timage architecture mismatch %s\n' "$display" "$((SECONDS-start))" "$digest" >> "$out/tests.tsv"
            return
        fi
        if [[ -n "$expected_id" ]]; then
            actual_id=$(docker run --rm --network none --entrypoint /bin/sh "$image" -ec '. /etc/os-release; printf "%s" "$ID"')
            if [[ "${actual_id,,}" != "$expected_id" ]]; then
                printf '%s\tSKIP\t%s\t%s identifies its userland as %s\n' "$display" "$((SECONDS-start))" "$digest" "$actual_id" >> "$out/tests.tsv"
                return
            fi
        fi
        rc=0
        timeout --kill-after=5s 600s docker run --rm --platform "linux/$ARCH" \
            --mount "type=bind,src=$bundle,dst=/packages,readonly" \
            --mount "type=bind,src=$repo/scripts/compat-container.sh,dst=/compat.sh,readonly" \
            "$image" bash /compat.sh "$ARCH" >> "$log" 2>&1 || rc=$?
        case $rc in
            0) if ! grep -Fxq "Install, initramfs, external module and purge passed: linux-image-$release $version ($ARCH)" "$log"; then
                   status=ERROR; detail='missing matching package test result'; fi ;;
            124|125|137) status=ERROR; detail="container or timeout rc=$rc" ;;
            *) status=FAIL; detail="package test rc=$rc"
               if grep -Eiq 'Temporary failure resolving|Failed to fetch|Connection timed out' "$log"; then status=ERROR; detail='distribution mirror unavailable'; fi ;;
        esac
        detail="$image $detail"
    else status=ERROR; detail='distribution image unavailable'; fi
    printf '%s\t%s\t%s\t%s\n' "$display" "$status" "$((SECONDS-start))" "$detail" >> "$out/tests.tsv"
    printf '%s: %s (%s)\n' "$distro" "$status" "$detail"
    if [[ $status != PASS ]]; then tail -20 "$log" >&2; fi
}
for distro in "${distributions[@]}"; do run_distribution "$distro" "$distro" ''; done
if [[ ${EXTENDED_DISTROS:-false} == true ]]; then
    while IFS=$'\t' read -r display platform image os_id; do
        if [[ "$ARCH" == "$platform" ]]; then run_distribution "$image" "$display" "$os_id"; fi
    done < "$repo/scripts/lab/extended-images.tsv"
fi
