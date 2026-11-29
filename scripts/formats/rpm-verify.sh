#!/usr/bin/env bash
# depmod re-creates its indexes during the package's installation script.
set -euo pipefail
release=$1
rc=0
rpm -V "kernel-xxtxtop-$release" "kernel-xxtxtop-$release-devel" > /tmp/verify-rpm || rc=$?
cat /tmp/verify-rpm
(( rc == 0 )) && exit 0
[[ -s /tmp/verify-rpm ]]
while read -r attributes path; do
    [[ $attributes == '.......T.' && $path == "/usr/lib/modules/$release/"* ]]
    case "${path#"/usr/lib/modules/$release/"}" in
        modules.alias|modules.alias.bin|modules.builtin.alias.bin|modules.builtin.bin|modules.dep|modules.dep.bin|modules.devname|modules.softdep|modules.symbols|modules.symbols.bin) ;;
        *) exit 1 ;;
    esac
done < /tmp/verify-rpm
