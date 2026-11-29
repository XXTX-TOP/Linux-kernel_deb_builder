#!/usr/bin/env bash
# A bounded rendezvous proves both independently logged test steps are running.
set -euo pipefail
test -f "tests/$CASE"
date +%s%N > "$RUNNER_TEMP/$SIDE.start"
for ((attempt=0; attempt<200; attempt++)); do
    [[ -s "$RUNNER_TEMP/$OTHER.start" ]] && break
    sleep 0.1
done
test -s "$RUNNER_TEMP/$OTHER.start"
python3 -m unittest discover -v -s tests -p "$CASE"
date +%s%N > "$RUNNER_TEMP/$SIDE.end"
mkdir -p "$RUNNER_TEMP/resources"
paste "$RUNNER_TEMP/$SIDE.start" "$RUNNER_TEMP/$SIDE.end" > "$RUNNER_TEMP/resources/overlap-$SIDE.txt"
