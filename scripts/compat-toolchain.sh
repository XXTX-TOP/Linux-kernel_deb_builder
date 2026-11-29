#!/usr/bin/env bash
# Restore the exact kernel.org release for users who build out-of-tree modules.
set -euo pipefail
bundle=$1 prefix=$2
record="$bundle/toolchain-provenance.json"
[[ -e $record ]] || exit 0
version=$(jq -er '.version | select(test("^[0-9]+\\.[0-9]+\\.[0-9]+$"))' "$record")
bash "$(dirname "$0")/xolt/kernel-llvm.sh" "$version" "$prefix"
jq -e --slurpfile built "$record" '. == $built[0]' "$prefix/provenance.json" > /dev/null
