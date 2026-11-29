#!/usr/bin/env bash
# Index the SDK's own packages using the same release's host tools.
set -euo pipefail
feed=$(realpath "$1")
sdk=$(realpath "$2")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
umask 077
export PATH="$sdk/staging_dir/host/bin:$PATH"
cd "$feed"
case "$(jq -er .format feed.json)" in
    apk)
        mkdir "$work/keys"
        openssl ecparam -name prime256v1 -genkey -noout -out "$work/signer.pem"
        openssl pkey -in "$work/signer.pem" -pubout -out "$work/keys/xxtx-feed.pem"
        for package in ./*.apk; do
            apk adbsign --allow-untrusted --reset-signatures --sign-key "$work/signer.pem" "$package"
            apk verify --keys-dir "$work/keys" "$package"
        done
        apk mkndx --keys-dir "$work/keys" --sign-key "$work/signer.pem" --output packages.adb ./*.apk
        cp "$work/keys/xxtx-feed.pem" .
        ;;
    ipk)
        export MKHASH="$sdk/staging_dir/host/bin/mkhash"
        bash "$sdk/scripts/ipkg-make-index.sh" . > Packages
        [[ $(grep -c '^Package: ' Packages) == 2 ]]
        gzip -nc Packages > Packages.gz
        usign -G -s "$work/signer" -p xxtx-feed.pub -c 'XXTX versioned OpenWrt feed'
        usign -S -m Packages -x Packages.sig -s "$work/signer"
        usign -V -m Packages -x Packages.sig -p xxtx-feed.pub
        ;;
esac
chmod 644 ./*
