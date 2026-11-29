#!/usr/bin/env bash
set -euo pipefail
if [[ $1 == --make ]]; then
    # Only these two GNU Make host binaries receive these flags.
    src=$2
    for variant in generic native; do
        out=/opt/make-$variant
        mkdir -p "$out/build"
        flags=-O2
        if [[ $variant == native ]]; then
            if [[ $(uname -m) == aarch64 ]]; then flags+=' -mcpu=native'; else flags+=' -march=native -mtune=native'; fi
        fi
        (cd "$out/build" && CFLAGS="$flags" "$src/configure" --prefix="$out" --disable-nls --without-guile &&
            make -j"$(nproc)" make && mkdir -p "$out/bin" && install -m755 make "$out/bin/make")
        printf '%s\n' "$flags" > "$out/flags"
    done
    exit
fi
prefix=$1
shift
mkdir -p "$prefix"/{bin,lib,real}
for tool in "$@"; do
    executable=$(command -v "$tool")
    cp -L "$executable" "$prefix/real/$tool"
    loader=$(readelf -lW "$executable" | sed -n 's/.*Requesting program interpreter: \([^]]*\).*/\1/p')
    [[ -n $loader ]]
    while IFS= read -r lib; do
        [[ -f $lib && $lib != "$executable" ]] || continue
        cp -L "$lib" "$prefix/lib/$(basename "$lib")"
        soname=$(readelf -dW "$lib" | sed -n 's/.*(SONAME).*\[\([^]]*\)\].*/\1/p')
        if [[ -n $soname && $soname != "$(basename "$lib")" ]]; then
            ln -sfn "$(basename "$lib")" "$prefix/lib/$soname"
        fi
    done < <(lddtree -l "$executable")
    cp -L "$loader" "$prefix/lib/$(basename "$loader")"
    printf '#!/bin/sh\nexec %s/lib/%s --library-path %s/lib %s/real/%s "$@"\n' \
        "$prefix" "$(basename "$loader")" "$prefix" "$prefix" "$tool" > "$prefix/bin/$tool"
    chmod +x "$prefix/bin/$tool"
done
