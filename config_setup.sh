#!/usr/bin/env bash
# Apply common packaging settings from the root of a configured kernel tree.
set -euo pipefail

scripts/config \
    --file "${1:-.config}" \
    --disable DEBUG_INFO_DWARF_TOOLCHAIN_DEFAULT \
    --disable DEBUG_INFO_DWARF4 \
    --disable DEBUG_INFO_DWARF5 \
    --enable DEBUG_INFO_NONE \
    --set-str SYSTEM_TRUSTED_KEYS "" \
    --set-str SYSTEM_REVOCATION_KEYS ""
