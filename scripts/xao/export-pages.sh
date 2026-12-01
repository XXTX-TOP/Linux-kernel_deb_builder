#!/usr/bin/env bash
# Retry an interrupted read-only export. GitHub ZIP digests are checked again on every attempt.
set -euo pipefail
log=$(mktemp)
trap 'rm -f -- "$log"' EXIT
for attempt in 1 2 3; do
    if "$@" > "$log" 2>&1; then
        cat "$log"
        exit 0
    else
        status=$?
    fi
    cat "$log" >&2
    if (( attempt == 3 )) || ! grep -Eq '^gh: .*HTTP (502|503|504)([^0-9]|$)' "$log"; then
        exit "$status"
    fi
    sleep "$((5 * attempt))"
done
