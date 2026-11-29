#!/usr/bin/env bash
# Extract only locked source archives after independent digest and signer verification.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
src=${1:?source directory}
shift
mkdir -p "$src"
src=$(cd "$src" && pwd)
export GNUPGHOME="$src/.gnupg"
install -d -m 700 "$GNUPGHOME"
gpg --batch --yes --dearmor -o "$GNUPGHOME/upstream.gpg" "$repo/scripts/xolt/keys/source-releases.asc"
lock="$repo/scripts/xolt/source-lock.json"
fetch() { curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 20 --max-time 900 "$1" -o "$2"; }
for component in "$@"; do
    entry=$(jq -ec --arg c "$component" '.[$c] // error("Unknown locked component")' "$lock")
    url=$(jq -r .url <<< "$entry")
    digest=$(jq -r .checksum <<< "$entry")
    archive="$src/$component.archive"
    fetch "$url" "$archive"
    case $digest in sha256:*) checker=sha256sum ;; sha512:*) checker=sha512sum ;; *) exit 2 ;; esac
    if ! printf '%s  %s\n' "${digest#*:}" "$archive" | "$checker" -c -; then exit 1; fi
    signer=$(jq -r '.signer // empty' <<< "$entry")
    if [[ -n $signer ]]; then
        fetch "$url.sig" "$archive.sig"
        gpgv --keyring "$GNUPGHOME/upstream.gpg" --status-fd 1 "$archive.sig" "$archive" > "$src/$component.gpg-status"
        awk -v expected="$signer" '$2=="VALIDSIG" {count++; actual=$3} END {exit !(count==1 && actual==expected)}' "$src/$component.gpg-status"
    fi
    mkdir "$src/$component"
    tar -xf "$archive" -C "$src/$component" --strip-components=1
    rm "$archive"
done
if [[ -d "$src/gcc" ]]; then
    while read -r digest name; do
        case "$name" in
            gmp-6.3.0.tar.bz2|mpfr-4.2.2.tar.bz2|mpc-1.3.1.tar.gz|isl-0.24.tar.bz2) ;;
            *) continue ;;
        esac
        fetch "https://gcc.gnu.org/pub/gcc/infrastructure/$name" "$src/$name"
        printf '%s  %s\n' "$digest" "$src/$name" | sha512sum -c -
        mkdir "$src/gcc/${name%%-*}"
        tar -xf "$src/$name" -C "$src/gcc/${name%%-*}" --strip-components=1
        rm "$src/$name"
    done < "$src/gcc/contrib/prerequisites.sha512"
    for dep in gmp mpfr mpc isl; do test -f "$src/gcc/$dep/configure"; done
fi
