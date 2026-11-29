#!/usr/bin/env bash
set -euo pipefail
run=$1
[[ $run =~ ^[1-9][0-9]*$ ]]
metadata=$(python3 openwrt/producer-records.py "$run")
sha=$(jq -er .commit <<< "$metadata")
git merge-base --is-ancestor "$sha" HEAD
for dest in firmware lab; do
    read -r id digest < <(jq -er --arg dest "$dest" '.artifacts[$dest]|[.id,.digest]|@tsv' <<< "$metadata")
    bash scripts/trusted-artifact.sh unzip "$id" "$digest" "$dest"
done
# Verify the official manifest again before deriving any upgrade metadata.
gpg --batch --dearmor -o "$RUNNER_TEMP/openwrt.gpg" openwrt/keys/build.asc
gpgv --keyring "$RUNNER_TEMP/openwrt.gpg" --status-fd 1 firmware/upstream-sha256sums.asc firmware/upstream-sha256sums |
    grep -F '[GNUPG:] VALIDSIG 92C561DE55AE6552F3C736B82B0151090606D1D9 ' >/dev/null
for name in profiles.json feeds.buildinfo config.buildinfo version.buildinfo; do
    sum=$(sha256sum "firmware/upstream-$name")
    grep -Fxq "${sum%% *} *$name" firmware/upstream-sha256sums
done
if [[ ${2:-firmware} == sdk ]]; then
    python3 openwrt/sdk-feed.py prepare firmware lab feed "$run" "$sha" "$GITHUB_REPOSITORY"
    exit 0
fi
python3 openwrt/release.py firmware lab "$run" "$sha" "$GITHUB_REPOSITORY"
cp lab/report.json firmware/network-report.json
