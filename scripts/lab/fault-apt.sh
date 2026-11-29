#!/usr/bin/env bash
# Exercise real apt-secure with a one-use test identity, isolated lists, and a harmless local deb.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
mkdir -p pool pkg/DEBIAN lists/partial
export GNUPGHOME="$work/key"
mkdir -m 700 "$GNUPGHOME"
cat > pkg/DEBIAN/control <<'CONTROL'
Package: lab-integrity-fixture
Version: 1
Architecture: all
Maintainer: Kernel Lab <lab@example.invalid>
Description: isolated apt integrity test
CONTROL
dpkg-deb --build --root-owner-group pkg pool/lab.deb >/dev/null
(cd pool && apt-ftparchive packages . > Packages && apt-ftparchive release . > Release)
gpg --batch --passphrase '' --quick-generate-key 'Disposable APT fixture <lab@example.invalid>' ed25519 sign 1d
gpg --batch --export > "$work/key.gpg"
gpg --batch --clearsign -o pool/InRelease pool/Release
printf 'deb [signed-by=%s/key.gpg] file:%s/pool ./\n' "$work" "$work" > sources.list
apt=(apt-get -o "Dir::Etc::sourcelist=$work/sources.list" -o Dir::Etc::sourceparts=-
     -o "Dir::State::lists=$work/lists" -o "APT::Sandbox::User=$(id -un)"
     -o APT::Update::Error-Mode=any -o Acquire::Languages=none)
"${apt[@]}" update > clean.log
"${apt[@]}" download lab-integrity-fixture >> clean.log
rm -- lab-integrity-fixture_1_all.deb
printf corrupt >> pool/lab.deb
if "${apt[@]}" download lab-integrity-fixture > tamper.log 2>&1; then cat tamper.log; exit 1; fi
grep -Ei 'Hash Sum mismatch|unexpected size|Hashes of expected file' tamper.log
printf '\ncorrupt\n' >> pool/Packages
mkdir -p fresh/partial
if "${apt[@]}" -o "Dir::State::lists=$work/fresh" update > corrupt.log 2>&1; then cat corrupt.log; exit 1; fi
grep -Ei 'Hash Sum mismatch|unexpected size|Hashes of expected file' corrupt.log
