#!/bin/sh
# No repository token, network, package scripts or private keys are used for this audit.
set -eu
arch=$1
apk --keys-dir /keys verify "/assets/Packages-$arch.adb" /assets/*-"$arch".apk >&2
apk --no-network --arch "$arch" --keys-dir /keys --repository "/assets/Packages-$arch.adb" \
    query --from none --fields name,version,arch --format json --all-matches 'linux-*'
