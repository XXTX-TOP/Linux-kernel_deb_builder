#!/usr/bin/env bash
set -euo pipefail
component=$1 optimization=$2 arch=$3
[[ $(dpkg --print-architecture) == "$arch" && $(</opt/xolt/share/xolt/variant) == "$component/$optimization/$arch" ]]
case "$component" in
    gcc) cc=gcc; cxx=g++; key=gcc ;;
    clang) cc=clang; cxx=clang++; key=llvm ;;
    binutils) cc=gcc; cxx=g++; key=binutils ;;
    *) exit 2 ;;
esac
expected=$(jq -r --arg k "$key" '.[$k].version' /opt/xolt/share/xolt/source-lock.json)
[[ $(command -v "$cc") == "/opt/xolt/bin/$cc" ]]
if [[ $component == clang ]]; then
    "$cc" --version | grep -F "$expected"
    for tool in clang++ llvm-ar llvm-nm llvm-objcopy ld.lld; do test -x "/opt/xolt/bin/$tool"; done
elif [[ $component == gcc ]]; then
    [[ $(gcc -dumpfullversion) == "$expected" ]]
    gcc -v
fi
if [[ $component != clang ]]; then
    for tool in as ld ar nm objcopy readelf; do [[ $(command -v "$tool") == "/opt/xolt/bin/$tool" ]]; done
    ld --version | grep -F "$(jq -r '.binutils.version' /opt/xolt/share/xolt/source-lock.json)"
fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
printf '%s\n' 'int add(int x, int y) { return x + y; }' > add.c
printf '%s\n' 'extern "C" int add(int, int);' 'int main() { return add(19, 23) != 42; }' > check.cc
"$cc" -O2 -Werror -c add.c -o add.o
if [[ $component == clang && $arch == arm64 ]]; then
    clang --target=thumbv8a-unknown-linux-gnueabi -ffreestanding -c add.c -o compat-vdso.o
    readelf -h compat-vdso.o | grep -E 'Machine:[[:space:]]+ARM$'
fi
if [[ $component == clang ]]; then llvm-ar rcs libfixture.a add.o; else ar rcs libfixture.a add.o; fi
"$cxx" -O2 -Werror check.cc libfixture.a -o check
./check
readelf -h check | grep 'Machine:'
echo "PASS: compiled C/C++, assembled, archived, linked and ran the native fixture"
