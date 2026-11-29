#!/usr/bin/env bash
set -euo pipefail
export GNUPGHOME
GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill all; rm -rf -- "$GNUPGHOME"' EXIT
fingerprint=F80FA41A60A38A65F3FA5C15E2CA2BED04CC7B7D
printf '%s' "$RELEASE_SIGNING_SUBKEY" | gpg --batch --import
unset RELEASE_SIGNING_SUBKEY
gpg --batch --import keys/release.asc
gpg --export "$fingerprint" > "$RUNNER_TEMP/project.gpg"
case ${1:-firmware} in
    firmware) cd firmware; manifest=upgrade.json ;;
    feed) cd feed; manifest=feed.json ;;
    *) exit 2 ;;
esac
sha256sum -- * > ../SHA256SUMS
mv ../SHA256SUMS .
for name in SHA256SUMS "$manifest"; do
    printf '%s\n' "$RELEASE_SIGNING_PASSPHRASE" | gpg --batch --pinentry-mode loopback --passphrase-fd 0 --local-user "$fingerprint" --digest-algo SHA256 --output "$name.sig" --detach-sign "$name"
    gpgv --keyring "$RUNNER_TEMP/project.gpg" "$name.sig" "$name"
done
sha256sum -c SHA256SUMS
