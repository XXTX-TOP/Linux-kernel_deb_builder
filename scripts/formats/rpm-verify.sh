#!/usr/bin/env bash
# Verify regenerated depmod indexes against this distribution's installed kmod.
set -euo pipefail
release=$1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
rc=0
rpm -V "kernel-xxtxtop-$release" "kernel-xxtxtop-$release-devel" > "$work/verify" || rc=$?
cat "$work/verify"
(( rc == 0 )) && exit 0
[[ -s $work/verify ]]
while read -r attributes path; do
    [[ $attributes =~ ^[.S]\.[.5]\.\.\.\.[.T]\.$ && $path == "/usr/lib/modules/$release/"* ]]
    name=${path#"/usr/lib/modules/$release/"}
    case "$name" in
        modules.alias|modules.alias.bin|modules.builtin.alias.bin|modules.builtin.bin|modules.dep|modules.dep.bin|modules.devname|modules.softdep|modules.symbols|modules.symbols.bin) ;;
        *) exit 1 ;;
    esac
    if [[ $attributes != '.......T.' ]]; then
        if [[ ! -d $work/indexes ]]; then
            mkdir "$work/indexes"
            depmod -o "$work/indexes" "$release"
        fi
        indexes="$work/indexes/lib/modules/$release"
        [[ -d $indexes ]] || indexes="$work/indexes/usr/lib/modules/$release"
        cmp "$indexes/$name" "$path"
    fi
done < "$work/verify"
