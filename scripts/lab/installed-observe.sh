#!/usr/bin/env bash
# Runs inside the installed guest. The second emulated UART is reserved for the observer.
set -euo pipefail
exec >/dev/ttyS1 2>&1
read -r stage family < /etc/xxtx-lab/stage
echo "XXTX_OBSERVER $stage $family $(uname -r)"
trap 'echo "XXTX_OBSERVER_ERROR stage=$stage line=$LINENO rc=$?"' ERR
[[ $(systemd-detect-virt) == kvm || $(systemd-detect-virt) == qemu ]]
test -b /dev/disk/by-id/virtio-XXTX-INSTALL-TARGET
cmdline=$(cat /proc/cmdline)
[[ "$cmdline" != *boot=live* && "$cmdline" != *boot=casper* && "$cmdline" == *ostree=* ]]
source /etc/os-release
[[ $ID == "$family" ]]
echo "XXTX_INSTALLED $stage $ID $VERSION_ID $(uname -r)"
cat /proc/cmdline
findmnt -no TARGET,SOURCE,FSTYPE,OPTIONS / /sysroot /persistent 2>/dev/null || true
marker=/usr/share/xxtx-atomic-proof/revision
if [[ $family == deepin ]]; then
    ctl=(deepin-immutable-ctl --wait --wait-boot --wait-timeout 4m)
    "${ctl[@]}" admin status -d all | tee "/boot/xxtx-status-$stage"
else
    ostree admin status | tee "/boot/xxtx-status-$stage"
fi
case "$stage" in
    base)
        [[ ! -e $marker ]]
        if [[ $family == deepin ]]; then
            "${ctl[@]}" snapshot create xxtx-before-update "Offline installed-system trial"
            "${ctl[@]}" snapshot list --json | tee /boot/xxtx-snapshots.json
            snapshot=$(python3 -c 'import json, sys
data = json.load(sys.stdin)
assert data["code"] == 0
snapshot, = [s["id"] for s in data["data"]["snapshot_list"] if s["name"] == "xxtx-before-update"]
print(snapshot)' < /boot/xxtx-snapshots.json)
            [[ $snapshot =~ ^[a-f0-9]{16,64}$ ]]
            printf '%s\n' "$snapshot" > /boot/xxtx-original-snapshot
            "${ctl[@]}" admin deploy --backup
            # Allow APT's local file acquisition while keeping all network repositories disabled.
            DEBIAN_FRONTEND=noninteractive apt-get -y -o Dir::Etc::sourcelist=/dev/null \
                -o Dir::Etc::sourceparts=- install /etc/xxtx-lab/marker.deb
            "${ctl[@]}" admin deploy --refresh
        else
            # The vendor's OSTree performs the deployment. The additive local commit gives
            # the test a deterministic offline update and a file visible only in that version.
            ref=$(awk '/^\*/{print $3;exit}' /boot/xxtx-status-base)
            osname=$(awk '/^\*/{print $2;exit}' /boot/xxtx-status-base)
            commit=${ref%%.*}
            [[ $commit =~ ^[a-f0-9]{64}$ && $osname =~ ^[a-z0-9_-]+$ ]]
            mkdir -p /run/xxtx-update/payload
            dpkg-deb -x /etc/xxtx-lab/marker.deb /run/xxtx-update/payload
            repo=/sysroot/ostree/repo
            [[ -d $repo ]] || repo=/ostree/repo
            ostree --repo="$repo" commit --branch=xxtx-lab-offline --subject="Disposable test update" \
                --tree="ref=$commit" --tree=dir=/run/xxtx-update/payload
            ostree admin deploy --os="$osname" --retain xxtx-lab-offline
            echo "$commit" >/boot/xxtx-original-commit
        fi
        ;;
    updated)
        [[ $(cat "$marker") == XXTX-OFFLINE-UPDATE ]]
        echo XXTX_UPDATED_MARKER_OK
        if [[ $family == deepin ]]; then
            snapshot=$(cat /boot/xxtx-original-snapshot)
            [[ $snapshot =~ ^[a-f0-9]{16,64}$ ]]
            "${ctl[@]}" admin deploy --finalize
            "${ctl[@]}" snapshot show "$snapshot"
            "${ctl[@]}" snapshot rollback "$snapshot"
        else
            commit=$(cat /boot/xxtx-original-commit)
            index=$(awk -v commit="$commit" '/^\*? *[a-zA-Z0-9_-]+ [0-9a-f]+\.[0-9]+/{if(index($0,commit)){print n+0;exit}n++}' /boot/xxtx-status-updated)
            [[ $index =~ ^[0-9]+$ ]]
            ostree admin set-default "$index"
        fi
        ;;
    rollback)
        [[ ! -e $marker ]]
        if [[ $family == openkylin ]]; then
            commit=$(cat /boot/xxtx-original-commit)
            grep -Eq "^\\* +[a-z0-9_-]+ +$commit\\." /boot/xxtx-status-rollback
        fi
        ;;
esac
sync
echo "XXTX_PHASE_DONE $stage $ID"
