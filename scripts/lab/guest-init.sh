#!/bin/busybox sh
# shellcheck disable=SC2016
# The single-quoted scripts passed to /bin/sh -ec expand in the timed child.
# PID 1 in an isolated QEMU guest. Emit results only after observing the target uname.
export PATH=/bin:/tools
/bin/busybox --install -s /bin
mount -t proc proc /proc || exit 1
mount -t sysfs sysfs /sys || exit 1
mount -t devtmpfs devtmpfs /dev || true
mount -t tmpfs -o size=192m tmpfs /tmp || exit 1
mkdir -p /dev/shm /sys/fs/cgroup /tmp/ltp
mount -t tmpfs -o size=16m tmpfs /dev/shm || true
mount -t cgroup2 none /sys/fs/cgroup || true
echo
printf 'XXTX_LAB_ID %s %s\n' "$(uname -r)" "$(uname -m)"
elapsed() { cut -d. -f1 /proc/uptime; }
record() { printf '\nXXTX_LAB_TEST\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4"; }
check() {
    label=$1; limit=$2; shift 2
    start=$(elapsed)
    timeout "$limit" "$@"
    result=$?
    state=PASS
    case "$result" in
        0) ;;
        4|32) state=SKIP ;;
        124|137|143) state=ERROR ;;
        *) state=FAIL ;;
    esac
    record "$label" "$state" "$(($(elapsed)-start))" "exit=$result"
}
check kselftest.timers.nanosleep 160 /bin/sh -ec '
    /tools/nanosleep > /tmp/ktap 2>&1 || { code=$?; cat /tmp/ktap; exit "$code"; }
    cat /tmp/ktap
    # Require at least one executed success, even when individual clocks return SKIP.
    grep -E "^ok [[:digit:]]+" /tmp/ktap | grep -Eiv "# *skip([ :]|$)" >/dev/null
    ! grep -E "^not ok [[:digit:]]+" /tmp/ktap >/dev/null
'
check storage.tmpfs 8 /bin/sh -ec 'echo reproducible > /tmp/io; sync; test "$(cat /tmp/io)" = reproducible'
check cpu.smp 8 /bin/sh -ec 'test "$(grep -c "^processor" /proc/cpuinfo)" -ge 2'
if [ "$(cat /level)" = L4 ]; then
    check scheduler.affinity 8 /tools/api affinity
    check security.seccomp 8 /tools/api seccomp
    if [ "$(cat /proc/sys/kernel/randomize_va_space 2>/dev/null)" -gt 0 ]; then
        check security.aslr 8 /bin/sh -ec 'first=$(/tools/api mapping); second=$(/tools/api mapping); test "$first" != "$second"'
    else record security.aslr SKIP 0 'userspace address randomization disabled'; fi
    ip link set lo up
    check network.ipv4 8 ping -c 2 -W 1 127.0.0.1
    if [ -e /proc/net/if_inet6 ]; then check network.ipv6 8 ping6 -c 1 ::1
    else record network.ipv6 SKIP 0 'IPv6 unavailable in guest'; fi
    if [ -e /sys/fs/cgroup/cgroup.controllers ]; then
        check scheduler.cgroup2 8 /bin/sh -ec 'mkdir /sys/fs/cgroup/labchild; test -r /sys/fs/cgroup/labchild/cgroup.events; rmdir /sys/fs/cgroup/labchild'
    else record scheduler.cgroup2 SKIP 0 'cgroup v2 unavailable'; fi
    if command -v unshare >/dev/null && [ -e /proc/self/ns/net ]; then
        check network.namespace 8 unshare -n /bin/sh -ec 'ip link set lo up; ping -c 1 -W 1 127.0.0.1'
    else record network.namespace SKIP 0 'guest net namespace or unshare unavailable'; fi
    if [ -b /dev/vda ]; then
        mkdir -p /mnt
        check storage.ext4 15 /bin/sh -ec 'mount -t ext4 /dev/vda /mnt; echo kernel-lab > /mnt/probe; sync; umount /mnt; mount -t ext4 -o ro /dev/vda /mnt; test "$(cat /mnt/probe)" = kernel-lab; umount /mnt'
    else record storage.ext4 SKIP 0 'VirtIO test block device unavailable in guest'; fi
    # The upstream getpid case forks 100 children with a one-second base limit.
    check ltp.getpid01 60 env LTP_TIMEOUT_MUL=10 /tools/getpid01
    check stress-ng 45 /tools/stress-ng --cpu 1 --vm 1 --vm-bytes 32M --timeout 8s --verify --metrics-brief
    check sysbench 35 /tools/sysbench cpu --threads=2 --time=4 run
    check memtester 35 /tools/memtester 2M 1
    check hackbench 35 /tools/hackbench -g 1 -l 25
    check cyclictest 35 /tools/cyclictest -q -l 100 -i 1000 -p 1
    check fio.tmpfs 35 /tools/fio --name=guest-tmpfs --filename=/tmp/fio-file --rw=randrw --size=4m --bs=4k --ioengine=sync --direct=0
    check iperf3.loopback 30 /bin/sh -ec '/tools/iperf3 -s -1 & server=$!; sleep 1; /tools/iperf3 -c 127.0.0.1 -t 2; wait "$server"'
    check iperf3.udp 30 /bin/sh -ec '/tools/iperf3 -s -1 & server=$!; sleep 1; /tools/iperf3 -u -b 5M -c 127.0.0.1 -t 2; wait "$server"'
fi
printf '\nXXTX_LAB_END %s %s\n' "$(uname -r)" "$(uname -m)"
sync
poweroff -f
