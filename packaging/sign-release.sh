#!/usr/bin/env bash
# The GitHub kernel-release environment holds only the signing subkey.
set -euo pipefail
trap 'echo "[E5002] Repository signing failed at line $LINENO" >&2' ERR
[[ $# == 2 && -d "$1" && -f "$2" ]] || { echo "[E1001] Expected ASSETS PUBLIC_KEY" >&2; exit 2; }
assets=$1 public_key=$2
export GNUPGHOME
GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill all; rm -rf -- "$GNUPGHOME"' EXIT
printf '%s' "$RELEASE_SIGNING_SUBKEY" | gpg --batch --import
unset RELEASE_SIGNING_SUBKEY
gpg --batch --import "$public_key"
fingerprint=$(gpg --batch --show-keys --with-colons "$public_key" | awk -F: '$1=="fpr" && !found {print $10; found=1}')
[[ "$fingerprint" =~ ^[0-9A-F]{40}$ ]]
gpg --batch --export "$fingerprint" > "$assets/xxtx-linux-kernel.gpg"
sign() {
    printf '%s\n' "$RELEASE_SIGNING_PASSPHRASE" | gpg --batch --pinentry-mode loopback --passphrase-fd 0 \
        --local-user "$fingerprint" --digest-algo SHA256 "$@"
}
cd "$assets"
sign --output InRelease --clearsign Release
sign --armor --output Release.gpg --detach-sign Release
sha256sum -- *.deb *.json *.tsv *.config *.log *.gpg Packages Packages.gz Release InRelease > SHA256SUMS
sign --output SHA256SUMS.sig --detach-sign SHA256SUMS
unset RELEASE_SIGNING_PASSPHRASE
gpgv --keyring "$PWD/xxtx-linux-kernel.gpg" InRelease
gpgv --keyring "$PWD/xxtx-linux-kernel.gpg" SHA256SUMS.sig SHA256SUMS
sha256sum -c SHA256SUMS
