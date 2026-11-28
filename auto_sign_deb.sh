#!/usr/bin/env bash
# Sign a package manifest interactively using the local GnuPG agent.
set -euo pipefail
if [[ $# -ne 2 || ! -f "$2" ]]; then
    echo "Usage: bash auto_sign_deb.sh SIGNING_FINGERPRINT SHA256SUMS" >&2
    exit 2
fi
gpg --local-user "$1" --output "$2.sig" --detach-sign -- "$2"
