#!/usr/bin/env bash
# Verify the upstream release before placing any source files in the build tree.
set -euo pipefail
version=$1 source=$2 work=$3
[[ "$version" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?(-rc[0-9]+)?$ ]]
export GNUPGHOME="$work/upstream-keys"
mkdir -m 700 "$GNUPGHOME"
download() { curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 20 "$1" -o "$2"; }

# WKD entries for the release maintainers listed on kernel.org/signature.html.
for key in pf113mfnx1f3eb1yiwhsipa91xfc7o4x e3n9xnm94c5apezqnj1pmrfuaoyfm8cf \
           7j1cnb5wfkj3ts7cgy4xz1gwsz9xs5mj; do
    download "https://kernel.org/.well-known/openpgpkey/hu/$key" "$work/wkd.gpg"
    gpg --batch --import "$work/wkd.gpg"
done
linus=ABAF11C65A2970B130ABE3C479BE3E4300411886
upstream_signers=("$linus" 647F28654894E3BD457199BE38DBBDC86092693E E27E5D8A3403A2EF66873BBCDEA66FF797772CDC)
tarball="linux-$version.tar"
case "$source" in
    "https://cdn.kernel.org/pub/linux/kernel/v${version%%.*}.x/$tarball.xz")
        cache=${SOURCE_CACHE:-$work}
        mkdir -p "$cache"
        archive="$cache/$tarball.xz"
        if [[ ! -s "$archive" ]]; then
            download "$source" "$work/download.xz" ||
                download "${source/cdn.kernel.org/mirrors.edge.kernel.org}" "$work/download.xz"
            mv "$work/download.xz" "$archive"
        fi
        download "${source%.xz}.sign" "$work/source.sign"
        xz -dc "$archive" > "$work/source.tar"
        gpg --batch --status-fd 1 --verify "$work/source.sign" "$work/source.tar" > "$work/verification"
        ;;
    "https://git.kernel.org/torvalds/t/$tarball.gz")
        # The cgit snapshot has no tarball signature. Verify Torvalds' tag itself.
        upstream_signers=("$linus")
        git init --bare -q "$work/upstream.git"
        git -C "$work/upstream.git" fetch --depth=1 https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git \
            "refs/tags/v$version:refs/tags/v$version"
        git -C "$work/upstream.git" verify-tag --raw "v$version" 2> "$work/verification"
        git -C "$work/upstream.git" archive --prefix=linux/ "v$version" > "$work/source.tar"
        ;;
    *) echo "Unsupported kernel.org source URL: $source" >&2; exit 2 ;;
esac
signer=$(awk '$1 == "[GNUPG:]" && $2 == "VALIDSIG" {print $NF}' "$work/verification")
if grep -Eq '^\[GNUPG:\] (EXPKEYSIG|REVKEYSIG|EXPSIG|BADSIG) ' "$work/verification" ||
   ! printf '%s\n' "${upstream_signers[@]}" | grep -Fxq "$signer"; then
    echo "Signature is not valid for an approved upstream release key" >&2
    exit 1
fi
printf '%s\n' "$signer" > "$work/upstream.fingerprint"
tar -xf "$work/source.tar" -C "$work/linux" --strip-components=1
rm "$work/source.tar"
