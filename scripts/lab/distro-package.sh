#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
target=$1 arch=$2 bundle=$(realpath "$3") out=$(realpath -m "$4")
resolve="$repo/scripts/distro-target.py"
mkdir -p "$out"
image=$(python3 "$resolve" image "$target" "$arch")
expected=$(python3 "$resolve" field "$target" os_id)
major=$(python3 "$resolve" field "$target" major)
docker pull --platform "linux/$arch" "$image"
[[ $(docker image inspect "$image" --format '{{.Architecture}}') == "$arch" ]]
docker run --rm --network none --entrypoint cat "$image" /etc/os-release > "$out/os-release"
python3 - "$out/os-release" "$expected" "$major" <<'PY'
import re, shlex, sys
from pathlib import Path
data = {}
for line in Path(sys.argv[1]).read_text().splitlines():
    if '=' not in line or line.startswith('#'):
        continue
    key, value = line.split('=',1)
    parts = shlex.split(value)
    data[key] = ' '.join(parts)
print(data.get('PRETTY_NAME'), data.get('VERSION_ID'))
if data.get('ID', '').lower() != sys.argv[2] or not re.fullmatch(re.escape(sys.argv[3]) + r'(?:[. ].*)?', data.get('VERSION_ID','')):
    sys.exit('The installed userland does not match the selected family and major version.')
PY
printf '%s\n' "$image" > "$out/image-ref.txt"
tools=$(mktemp -d)
trap 'rm -rf -- "$tools"' EXIT
bash "$repo/scripts/compat-toolchain.sh" "$bundle" "$tools/llvm"
mounts=()
if [[ -d $tools/llvm ]]; then mounts+=(--mount "type=bind,src=$tools/llvm,dst=/opt/xxtx-llvm,readonly"); fi
timeout --kill-after=10s 18m docker run --rm --platform "linux/$arch" \
    "${mounts[@]}" --mount "type=bind,src=$bundle,dst=/packages,readonly" \
    --mount "type=bind,src=$repo/scripts/compat-container.sh,dst=/compat.sh,readonly" \
    --mount "type=bind,src=/etc/ssl/certs/ca-certificates.crt,dst=/vendor-ca.crt,readonly" \
    -e "VENDOR_TARGET=$target" -e CHECK_DKMS=true "$image" bash /compat.sh "$arch" 2>&1 | tee "$out/install.log"
