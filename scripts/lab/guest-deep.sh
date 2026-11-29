#!/bin/busybox sh
# shellcheck disable=SC2016
# Single-quoted test bodies run in timed children of the guest's PID 1.
for driver in virtio_pci virtio_mmio virtio_blk dummy 8021q wireguard tcp_bbr nf_tables nft_counter overlay zram btrfs xfs ntfs3 dm_mod md_mod raid1; do
    modprobe "$driver" 2>/dev/null || :
done
lab_disk() {
    for serial_file in /sys/class/block/vd*/serial; do
        [ -r "$serial_file" ] || continue
        [ "$(cat "$serial_file")" = "lab-$1" ] || continue
        disk_dir=${serial_file%/serial}
        printf '/dev/%s\n' "${disk_dir##*/}"; return
    done
    return 1
}
for fs in ext4 btrfs xfs ntfs; do
    type=$fs
    [ "$fs" != ntfs ] || type=ntfs3
    block=$(lab_disk "$fs")
    if [ "$fs" = ext4 ]; then
        if [ -b "$block" ]; then check virtio.block 10 /bin/sh -ec 'test "$(blockdev --getsize64 "$1")" -gt 0' sh "$block"
        else record virtio.block SKIP 0 'guest VirtIO block driver unavailable'; fi
    fi
    if [ -b "$block" ] && grep -qw "$type" /proc/filesystems; then
        mkdir -p "/mnt/$fs"
        check "storage.$type" 35 /bin/sh -ec 'mount -t "$1" "$2" "$3"; echo kernel-lab > "$3/probe"; sync; umount "$3"; mount -t "$1" -o ro "$2" "$3"; test "$(cat "$3/probe")" = kernel-lab; umount "$3"' sh "$type" "$block" "/mnt/$fs"
    else record "storage.$type" SKIP 0 'required filesystem driver or identified VirtIO disk unavailable'; fi
done
pv=$(lab_disk lvm)
if [ -b "$pv" ] && [ -d /sys/module/dm_mod ]; then
    mkdir -p /run/lock/lvm /run/lvm /etc/lvm
    check storage.lvm 35 /bin/sh -ec 'export DM_DISABLE_UDEV=1; conf="devices { use_devicesfile=0 } activation { udev_sync=0 udev_rules=0 } backup { backup=0 archive=0 }"; /tools/lvm pvcreate --config "$conf" -y "$1"; /tools/lvm vgcreate --config "$conf" labvg "$1"; /tools/lvm lvcreate --config "$conf" --activate n --zero n -L 8M -n result labvg; /tools/lvm lvs --config "$conf" labvg/result; /tools/lvm vgremove --config "$conf" -ff -y labvg; /tools/lvm pvremove --config "$conf" -y "$1"' sh "$pv"
else record storage.lvm SKIP 0 'identified scratch PV or device mapper unavailable'; fi
raid_a=$(lab_disk raid1); raid_b=$(lab_disk raid2)
if [ -b "$raid_a" ] && [ -b "$raid_b" ] && [ -r /proc/mdstat ] && [ -d /sys/module/raid1 ]; then
    check storage.raid1 35 /bin/sh -ec '/tools/mdadm --create /dev/md127 --run --level=1 --raid-devices=2 "$1" "$2"; /tools/mdadm --detail /dev/md127; dd if=/dev/zero of=/dev/md127 bs=4096 count=1; /tools/mdadm --stop /dev/md127' sh "$raid_a" "$raid_b"
else record storage.raid1 SKIP 0 'RAID1 driver or pair of identified scratch disks unavailable'; fi
if grep -qw overlay /proc/filesystems; then
    check storage.overlayfs 12 /bin/sh -ec 'mkdir -p /tmp/ov/l /tmp/ov/u /tmp/ov/w /tmp/ov/m; echo lower > /tmp/ov/l/file; mount -t overlay overlay -o lowerdir=/tmp/ov/l,upperdir=/tmp/ov/u,workdir=/tmp/ov/w /tmp/ov/m; echo upper > /tmp/ov/m/file; test "$(cat /tmp/ov/l/file)" = lower; test "$(cat /tmp/ov/u/file)" = upper; umount /tmp/ov/m'
else record storage.overlayfs SKIP 0 'OverlayFS unavailable'; fi
if /tools/ip link add labdummy type dummy; then
    if [ -d /sys/module/8021q ] || [ -e /proc/net/vlan/config ]; then
        check network.vlan 10 /bin/sh -ec '/tools/ip link add link labdummy name labvlan type vlan id 42; /tools/ip -d link show dev labvlan | grep -q "id 42"; /tools/ip link del labvlan'
    else record network.vlan SKIP 0 '802.1Q unavailable'; fi
    if grep -Fqx CONFIG_BPF_SYSCALL=y /kernel.config && mount -t bpf bpf /sys/fs/bpf; then
        check network.ebpf_load 12 /bin/sh -ec '/tools/bpftool prog load /tools/xdp-pass.o /sys/fs/bpf/lab-pass type xdp; /tools/bpftool prog show pinned /sys/fs/bpf/lab-pass'
        if [ -e /sys/fs/bpf/lab-pass ]; then
            check network.xdp_pass 12 /bin/sh -ec '/tools/ip link set dev labdummy xdpgeneric pinned /sys/fs/bpf/lab-pass; /tools/ip -details link show labdummy | grep -q "prog/xdp"; /tools/ip link set dev labdummy xdpgeneric off'
        else record network.xdp_pass SKIP 0 'verified test program could not be pinned'; fi
    else
        record network.ebpf_load SKIP 0 'BPF syscall or guest bpffs unavailable'
        record network.xdp_pass SKIP 0 'BPF syscall or guest bpffs unavailable'
    fi
    /tools/ip link del labdummy
else
    record network.vlan SKIP 0 'dummy link unavailable'
    record network.ebpf_load SKIP 0 'private dummy link fixture unavailable'
    record network.xdp_pass SKIP 0 'private dummy link fixture unavailable'
fi
if [ -d /sys/module/wireguard ]; then
    check network.wireguard 10 /bin/sh -ec 'umask 077; /tools/ip link add labwg type wireguard; /tools/wg genkey > /tmp/wg.key; /tools/wg set labwg private-key /tmp/wg.key; test "$(/tools/wg show labwg public-key)" != "(none)"; /tools/ip link del labwg; rm -f /tmp/wg.key'
else record network.wireguard SKIP 0 'WireGuard driver unavailable'; fi
if [ -d /sys/module/nf_tables ]; then
    check network.nftables 10 /bin/sh -ec '/tools/nft add table inet lab; /tools/nft list table inet lab | grep -q "table inet lab"; /tools/nft delete table inet lab'
else record network.nftables SKIP 0 'netfilter tables unavailable'; fi
if grep -qw bbr /proc/sys/net/ipv4/tcp_available_congestion_control; then
    check network.bbr 10 /tools/api bbr
else record network.bbr SKIP 0 'BBR congestion control unavailable'; fi
if [ -w /sys/block/zram0/disksize ]; then
    check memory.zram 12 /bin/sh -ec 'echo 8M > /sys/block/zram0/disksize; mkswap /dev/zram0; swapon /dev/zram0; grep -q zram0 /proc/swaps; swapoff /dev/zram0'
else record memory.zram SKIP 0 'zram block device unavailable'; fi
if [ -r /sys/kernel/mm/lru_gen/enabled ] && read -r mask < /sys/kernel/mm/lru_gen/enabled && [ "$((mask & 1))" -eq 1 ]; then
    check memory.mglru 12 /bin/sh -ec 'dd if=/dev/zero of=/tmp/mglru-pages bs=4096 count=256; test "$(wc -c < /tmp/mglru-pages)" -eq 1048576; rm /tmp/mglru-pages'
else record memory.mglru SKIP 0 'MGLRU unavailable or disabled'; fi
if [ -w /proc/sys/vm/nr_hugepages ]; then
    check memory.hugepages 10 /bin/sh -ec 'echo 1 > /proc/sys/vm/nr_hugepages; test "$(cat /proc/sys/vm/nr_hugepages)" -ge 1; echo 0 > /proc/sys/vm/nr_hugepages'
else record memory.hugepages SKIP 0 'explicit huge pages unavailable'; fi
if [ -w /sys/devices/system/cpu/cpu1/online ]; then
    check cpu.hotplug 12 /bin/sh -ec 'f=/sys/devices/system/cpu/cpu1/online; echo 0 > "$f"; test "$(cat "$f")" = 0; echo 1 > "$f"; test "$(cat "$f")" = 1'
else record cpu.hotplug SKIP 0 'guest CPU 1 is not hotpluggable'; fi
check sysbench.memory 20 /tools/sysbench memory --memory-total-size=32M run
check sysbench.threads 20 /tools/sysbench threads --threads=2 --time=2 run
check lmbench.lat_syscall 40 /tools/lat_syscall -P 1 -N 2 null
check perf.sched_pipe 20 /tools/perf bench sched pipe -l 2000
check netperf.loopback 30 /bin/sh -ec '/tools/ip addr add 192.0.2.1/32 dev lo; /tools/netserver -D -4 -L 192.0.2.1 -p 12865 & pid=$!; trap "kill $pid 2>/dev/null || true" EXIT; sleep 1; /tools/netperf -4 -L 192.0.2.1 -H 192.0.2.1 -p 12865 -l 3 -t TCP_RR'
check unixbench.pipe 15 /tools/unixbench-pipe 3
check stream 40 /bin/sh -ec '/tools/stream > /tmp/stream-result; cat /tmp/stream-result; grep -q "Solution Validates" /tmp/stream-result'
check coremark 100 /bin/sh -ec '/tools/coremark > /tmp/core-result; cat /tmp/core-result; grep -q "Correct operation validated" /tmp/core-result'
check will-it-scale.dup 35 /tools/will-it-scale -t 2 -s 2 -n
check schbench 35 /tools/schbench -m 1 -t 1 -r 3
