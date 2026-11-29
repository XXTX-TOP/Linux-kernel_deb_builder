#!/usr/bin/env bash
# Build explicitly selected CPU, memory and scheduling workloads for the native guest.
set -euo pipefail
root=$(realpath "$1") evidence=$(realpath "$2")
here=$(cd "$(dirname "$0")" && pwd)
checkout() {
    local name=$1 repo=$2 sha=$3
    git init -q "$name"
    git -C "$name" fetch -q --depth=1 "$repo" "$sha"
    git -C "$name" checkout --quiet --detach "$sha"
    [[ $(git -C "$name" rev-parse HEAD) == "$sha" ]]
    printf '%s\t%s\t%s\n' "$name" "$repo" "$sha" >> "$evidence/benchmark-sources.tsv"
}
install_tool() { python3 "$here/copy-binary.py" "$root" "$1" "$2"; }
checkout stream https://github.com/jeffhammond/STREAM.git 6703f7504a38a8da96b353cadafa64d3c2d7a2d3
cc -O2 -DSTREAM_ARRAY_SIZE=2000000 -DNTIMES=5 stream/stream.c -o stream/stream -lm
install_tool stream/stream stream
checkout coremark https://github.com/eembc/coremark.git 1f483d5b8316753a742cbf5590caf5bd0a4e4777
make -C coremark PORT_DIR=linux ITERATIONS=0 XCFLAGS=-DPERFORMANCE_RUN=1 compile
install_tool coremark/coremark.exe coremark
checkout unixbench https://github.com/kdlucas/byte-unixbench.git 357c27188a54d3963bc4372dc7bf5c545e89e0fd
make -C unixbench/UnixBench pgms/pipe
install_tool unixbench/UnixBench/pgms/pipe unixbench-pipe
checkout scale https://github.com/antonblanchard/will-it-scale.git 75f66e45697e6f5f49c33dd950c4e6b289198f8f
make -C scale dup1_threads
install_tool scale/dup1_threads will-it-scale
checkout schbench https://git.kernel.org/pub/scm/linux/kernel/git/mason/schbench.git 6300b8f3a8922c61ea6bb2cdfa1901a42c0cc6fc
make -C schbench
install_tool schbench/schbench schbench
latency=$(dpkg-query -L lmbench | awk '/\/lat_syscall$/ {print; exit}')
install_tool "$latency" lat_syscall
for tool in perf bpftool; do
    executable=$(find -L /usr/lib/linux-tools -type f -name "$tool" | LC_ALL=C sort -V | tail -1)
    install_tool "$executable" "$tool"
done
clang -target bpfel -O2 -g -I"/usr/include/$(cc -print-multiarch)" -c "$here/guest-xdp.c" -o "$root/tools/xdp-pass.o"
for tool in netperf netserver ip nft wg lvm mdadm; do install_tool "$(command -v "$tool")" "$tool"; done
