#!/usr/bin/env bash
# Keep compiler feature probes out of the training set. Run once per selected C object.
set -euo pipefail
for arg in "$@"; do
    case "$arg" in
        */init/main.c|*/kernel/sched/core.c|*/mm/memory.c)
            unit=${arg##*/}
            export LLVM_PROFILE_FILE="${XOLT_PROFILE_DIR:?}/${unit%.c}-%p.profraw"
            exec "${XOLT_INSTRUMENTED_CLANG:?}" "$@"
            ;;
    esac
done
exec clang "$@"
