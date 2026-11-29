#!/usr/bin/env bash
# Install the locked kernel.org PGO LLVM for the native host.
set -euo pipefail
version=${1:?LLVM version}
prefix=${2:?new installation directory}
arch=$(dpkg --print-architecture)
case "$arch" in amd64) host=x86_64 ;; arm64) host=aarch64 ;; *) exit 2 ;; esac
lock="$(dirname "$0")/llvm-lock.json"
sha=$(jq -er --arg version "$version" --arg arch "$arch" '.[$version][$arch] | select(test("^[0-9a-f]{64}$"))' "$lock")
commit=$(jq -er --arg version "$version" '.[$version].commit' "$lock")
base="https://cdn.kernel.org/pub/tools/llvm/files/llvm-$version-$host.tar"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
fetch() { curl --proto '=https' --proto-redir '=https' -fLsS --retry 4 --connect-timeout 15 "$1" -o "$2"; }
fetch "$base.xz" "$tmp/llvm.tar.xz"
printf '%s  %s\n' "$sha" "$tmp/llvm.tar.xz" | sha256sum -c -
fetch "$base.sign" "$tmp/llvm.sign"
fetch 'https://kernel.org/.well-known/openpgpkey/hu/f4fk1gdgyoeakzdpeuk5smpgq6iygc1i' "$tmp/maintainer.gpg"
xz -dc "$tmp/llvm.tar.xz" | gpgv --status-fd 3 --keyring "$tmp/maintainer.gpg" "$tmp/llvm.sign" - 3>"$tmp/status"
awk '$2 == "VALIDSIG" { count++; if ($3 == "7BE325C731319CCD01D8CA921D6B269171C01A96" && $NF == "2437CB76E544CB6AB3D9DFD399739260CB6CB716") valid++ } END {exit !(count == 1 && valid == 1)}' "$tmp/status"
mkdir "$prefix"
tar -xJf "$tmp/llvm.tar.xz" --strip-components=1 -C "$prefix"
"$prefix/bin/clang" --version | tee "$tmp/version"
grep -F "clang version $version " "$tmp/version"
jq -n --arg arch "$arch" --arg source "$base.xz" --arg sha256 "$sha" --arg version "$version" --arg commit "$commit" \
    '{compiler:"clang",pgo:true,source:$source,sha256:$sha256,version:$version,llvm_commit:$commit,host:$arch,
      signer:"7BE325C731319CCD01D8CA921D6B269171C01A96",cpu_baseline:"kernel.org upstream host binary"}' > "$prefix/provenance.json"
