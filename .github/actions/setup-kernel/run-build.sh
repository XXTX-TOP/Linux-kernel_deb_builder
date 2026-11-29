#!/usr/bin/env bash
# Preserve the build entry point, runner-owned workspace files and Actions file commands.
set -euo pipefail
if [[ -z ${KERNEL_TOOLCHAIN_IMAGE:-} ]]; then exec bash build_action.sh "$@"; fi
[[ $KERNEL_TOOLCHAIN_IMAGE =~ ^ghcr\.io/[a-z0-9_.-]+/[a-z0-9_.-]+-toolchain-(gcc|clang)@sha256:[a-f0-9]{64}$ ]]
work=$(pwd -P)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
touch "$scratch/output" "$scratch/summary"
vars=(CONFIG_PATH COMPILER EXPECTED_ARCH PROFILE DISTRIBUTION HARDWARE USE_CCACHE CCACHE_DIR CCACHE_MAXSIZE SOURCE_CACHE
      GITHUB_RUN_NUMBER DEFER_VALIDATION DEB_COMPRESSION BUILD_JOBS KBUILD_INCREMENTAL_TEST)
options=()
for name in "${vars[@]}"; do options+=(--env "$name"); done
status=0
docker run --rm --init --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" --workdir "$work" --env HOME=/tmp \
    --mount "type=bind,src=$work,dst=$work" --mount "type=bind,src=$scratch,dst=/run/kernel-job" \
    --env GITHUB_OUTPUT=/run/kernel-job/output --env GITHUB_STEP_SUMMARY=/run/kernel-job/summary \
    "${options[@]}" "$KERNEL_TOOLCHAIN_IMAGE" bash build_action.sh "$@" || status=$?
if [[ -n ${GITHUB_OUTPUT:-} ]]; then cat "$scratch/output" >> "$GITHUB_OUTPUT"; fi
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then cat "$scratch/summary" >> "$GITHUB_STEP_SUMMARY"; fi
exit "$status"
