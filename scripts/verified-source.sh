#!/usr/bin/env bash
# Verify the upstream release before placing any source files in the build tree.
set -euo pipefail
version=$1 source=$2 work=$3
policy=$(cd "$(dirname "$0")/.." && pwd)/src/kernel_builder/upstream.py
kind=$(python3 "$policy" source-kind "$version" "$source")
# GnuPG opens UNIX sockets even in no-autostart mode. A checkout path can exceed
# Linux's sockaddr_un length before the agent socket suffix is appended.
GNUPGHOME=$(mktemp -d /tmp/xxtx-kernel-keys.XXXXXXXX)
export GNUPGHOME
trap 'rm -rf -- "$GNUPGHOME"' EXIT
download() { curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 20 "$1" -o "$2"; }

signature_error() {
    local status=$1
    printf '[E2003] Linux %s upstream signature verification: %s\n' "$version" "$2" >&2
    exit "$status"
}

# WKD entries for the release maintainers listed on kernel.org/signature.html.
for key in pf113mfnx1f3eb1yiwhsipa91xfc7o4x e3n9xnm94c5apezqnj1pmrfuaoyfm8cf \
           7j1cnb5wfkj3ts7cgy4xz1gwsz9xs5mj; do
    download "https://kernel.org/.well-known/openpgpkey/hu/$key" "$work/wkd.gpg" ||
        signature_error "$?" "could not download a maintainer key"
    # Verification needs only public keys. Avoid starting an agent in unprivileged build containers.
    gpg --batch --no-autostart --import "$work/wkd.gpg" ||
        signature_error "$?" "could not import a maintainer key"
done
tarball="linux-$version.tar"
case "$kind" in
    tarball)
        cache=${SOURCE_CACHE:-$work}
        mkdir -p "$cache"
        archive="$cache/$tarball.xz"
        if [[ ! -s "$archive" ]]; then
            download "$source" "$work/download.xz" ||
                download "${source/cdn.kernel.org/mirrors.edge.kernel.org}" "$work/download.xz"
            mv "$work/download.xz" "$archive"
        fi
        download "${source%.xz}.sign" "$work/source.sign" ||
            signature_error "$?" "could not download the detached signature"
        xz -dc "$archive" > "$work/source.tar"
        gpg --batch --status-fd 1 --verify "$work/source.sign" "$work/source.tar" > "$work/verification" ||
            signature_error "$?" "GnuPG rejected the detached signature"
        ;;
    git-tag)
        # The cgit snapshot has no tarball signature. Verify Torvalds' tag itself.
        git init --bare -q "$work/upstream.git"
        git -C "$work/upstream.git" fetch --depth=1 https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git \
            "refs/tags/v$version:refs/tags/v$version"
        git -C "$work/upstream.git" verify-tag --raw "v$version" 2> "$work/verification" ||
            signature_error "$?" "Git rejected the upstream tag signature"
        git -C "$work/upstream.git" archive --prefix=linux/ "v$version" > "$work/source.tar"
        ;;
    *) echo "Unsupported kernel.org source URL: $source" >&2; exit 2 ;;
esac
python3 "$policy" verified-signer "$kind" "$work/verification" > "$work/upstream.fingerprint" ||
    signature_error "$?" "the signature does not meet the release-key policy"
source_hash=$(sha256sum "$work/source.tar")
source_commit=$(git get-tar-commit-id < "$work/source.tar") || source_commit=''
if [[ $kind == git-tag ]]; then source_commit=$(git -C "$work/upstream.git" rev-parse "v$version^{commit}"); fi
jq -n --arg kind "$kind" --arg hash "${source_hash%% *}" --arg commit "$source_commit" \
    '{kind:$kind,tar_sha256:$hash,git_commit:(if $commit=="" then null else $commit end)}' > "$work/upstream-source.json"
tar -xf "$work/source.tar" -C "$work/linux" --strip-components=1
rm "$work/source.tar"
