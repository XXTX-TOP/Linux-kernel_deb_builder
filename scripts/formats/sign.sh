#!/usr/bin/env bash
set -euo pipefail
umask 077
export GNUPGHOME
GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill all; rm -rf -- "$GNUPGHOME"' EXIT
fingerprint=F80FA41A60A38A65F3FA5C15E2CA2BED04CC7B7D
printf '%s' "$RELEASE_SIGNING_SUBKEY" | gpg --batch --import
unset RELEASE_SIGNING_SUBKEY
gpg --batch --import keys/release.asc
printf '%s\n' "$RELEASE_SIGNING_PASSPHRASE" > "$GNUPGHOME/pass"
unset RELEASE_SIGNING_PASSPHRASE
sign() {
    gpg --batch --pinentry-mode loopback --passphrase-file "$GNUPGHOME/pass" --local-user "$fingerprint" --digest-algo SHA256 --detach-sign "$1"
}
version=$(jq -er .version amd64/input.json)
tag="formats-v$version-r$INPUT_RUN"
base="https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/"
mkdir -p delivery indexes/pacman/x86_64
db="$GNUPGHOME/rpm"
mkdir "$db"
rpm --dbpath "$db" --import keys/release.asc
for arch in amd64 arm64; do
    dir="indexes/rpm/$arch"
    mkdir -p "$dir"
    cp "$arch"/rpm/*.rpm "$dir/"
    for rpm in "$dir/"*.rpm; do
        rpmsign --define "__gpg /usr/bin/gpg" --define "_gpg_name $fingerprint" \
            --define "_gpg_sign_cmd_extra_args --pinentry-mode loopback --passphrase-file $GNUPGHOME/pass" --addsign "$rpm"
        rpmkeys --dbpath "$db" -Kv "$rpm" | tee rpm-verification.log
        grep -Eq 'Signature.*: OK' rpm-verification.log
    done
    createrepo_c --baseurl "$base" "$dir"
    gpg --batch --pinentry-mode loopback --passphrase-file "$GNUPGHOME/pass" --local-user "$fingerprint" --armor --output "$dir/repodata/repomd.xml.asc" --detach-sign "$dir/repodata/repomd.xml"
    gpg --batch --verify "$dir/repodata/repomd.xml.asc" "$dir/repodata/repomd.xml"
    mv "$dir/"*.rpm delivery/
    cp "$arch/"*.tar.zst delivery/
    cp "$arch/input.json" "delivery/input-$arch.json"
done
pdir="$PWD/indexes/pacman/x86_64"
cp amd64/pacman/*.pkg.tar.zst "$pdir/"
for pkg in "$pdir/"*.pkg.tar.zst; do sign "$pkg"; done
image=docker.io/library/archlinux@sha256:bddb91b7a73f31ed6be307fc8ec75e5dd59ff8ccf6c5a1bbb8205f14702c6b4a
chmod 755 "$pdir"
docker run --rm -v "$pdir:/repo" "$image" bash -ec 'cd /repo; repo-add --include-sigs xxtx.db.tar.gz ./*.pkg.tar.zst'
sudo chown -R "$(id -u):$(id -g)" "$pdir"
for name in db files; do
    sign "$pdir/xxtx.$name.tar.gz"
    cp --remove-destination "$pdir/xxtx.$name.tar.gz" "$pdir/xxtx.$name"
    cp "$pdir/xxtx.$name.tar.gz.sig" "$pdir/xxtx.$name.sig"
done
mv "$pdir/"*.pkg.tar.zst{,.sig} delivery/
tar -czf delivery/repository-metadata.tar.gz -C indexes .
cp keys/release.asc delivery/
jq -n --arg version "$version" --arg tag "$tag" --arg source "https://github.com/$GITHUB_REPOSITORY/actions/runs/$INPUT_RUN" '{version:$version,tag:$tag,evidence:$source,architectures:["amd64","arm64"],pacman:["x86_64"]}' > delivery/formats.json
cd delivery
sha256sum -- * > ../SHA256SUMS
mv ../SHA256SUMS .
sign SHA256SUMS
gpg --verify SHA256SUMS.sig SHA256SUMS
sha256sum -c SHA256SUMS
