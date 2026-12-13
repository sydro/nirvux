#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Runs only in the temporary RAM installer; touches USRDATA (p20) explicitly.
set -eu
fail() { echo "NIRVUX_INSTALL_FAIL: $*" >&2; exit 1; }
mode=${1:---check}
case "$mode" in --check|--execute) ;; *) fail 'usage: --check or --execute' ;; esac
[ "$(id -u)" = 0 ] || fail 'root required'
[ "$(cat /etc/alpine-release)" = 3.24.4 ] || fail 'unexpected Alpine release'
grep -q ' / tmpfs ' /proc/mounts || fail 'installer is not running from RAM'
case "${NIRVUX_EMMC_CID:-}" in
    *[!0-9a-f]*|'') fail 'set NIRVUX_EMMC_CID to 32 lowercase hex digits' ;;
esac
[ "${#NIRVUX_EMMC_CID}" = 32 ] || fail 'invalid CID length'
case "${NIRVUX_ROOTFS_SHA256:-}" in
    *[!0-9a-f]*|'') fail 'set NIRVUX_ROOTFS_SHA256' ;;
esac
[ "${#NIRVUX_ROOTFS_SHA256}" = 64 ] || fail 'invalid SHA-256 length'

emmc=
for path in /sys/block/mmcblk*; do
    [ -r "$path/device/type" ] || continue
    [ "$(cat "$path/device/type")" = MMC ] || continue
    [ -z "$emmc" ] || fail 'multiple eMMC devices'
    emmc=${path##*/}
done
[ -n "$emmc" ] || fail 'eMMC not found'
sys=/sys/block/$emmc
[ "$(cat "$sys/device/cid")" = "$NIRVUX_EMMC_CID" ] || fail 'CID mismatch'
[ "$(cat "$sys/size")" = 30535680 ] || fail 'eMMC size mismatch'
[ "$(cat "$sys/${emmc}p20/start")" = 2902784 ] || fail 'USRDATA start mismatch'
[ "$(cat "$sys/${emmc}p20/size")" = 27589888 ] || fail 'USRDATA size mismatch'
grep -qx 'PARTNAME=USRDATA' "$sys/${emmc}p20/uevent" || fail 'p20 is not USRDATA'
[ "$(cat "$sys/${emmc}p10/start")" = 72448 ] || fail 'BOOTIMG layout mismatch'
[ "$(cat "$sys/${emmc}p11/start")" = 84736 ] || fail 'RECOVERY layout mismatch'
target=/dev/${emmc}p20
grep -q "^$target " /proc/mounts && fail 'USRDATA already mounted'
command -v mke2fs >/dev/null || fail 'e2fsprogs missing'
command -v e2fsck >/dev/null || fail 'e2fsprogs missing'
echo "NIRVUX_INSTALL_CHECK_OK device=$target cid=$NIRVUX_EMMC_CID"
[ "$mode" = --execute ] || exit 0

mountpoint=/mnt/nirvux-target
archive=$mountpoint/.nirvux-rootfs.tar.gz
mkdir -p "$mountpoint"
cleanup() {
    sync
    umount "$mountpoint" 2>/dev/null || true
    blockdev --setro "$target" 2>/dev/null || true
    blockdev --setro "/dev/$emmc" 2>/dev/null || true
}
trap cleanup EXIT
echo 512 > "$sys/queue/max_sectors_kb" || fail 'cannot set safe I/O limit'
blockdev --setrw "/dev/$emmc" || fail 'cannot unlock eMMC'
for part in /dev/${emmc}p*; do
    [ -b "$part" ] || continue
    if [ "$part" = "$target" ]; then
        blockdev --setrw "$part" || fail 'cannot unlock USRDATA'
    else
        blockdev --setro "$part" || fail "cannot lock $part"
    fi
done
for boot in /dev/${emmc}boot*; do
    [ -b "$boot" ] && blockdev --setro "$boot"
done
echo "NIRVUX_FORMATTING $target"
mke2fs -t ext4 -F -m 1 -O ^64bit,^orphan_file \
    -E lazy_itable_init=0,lazy_journal_init=0 -L B8000ROOT "$target"
mount -t ext4 -o rw,noatime "$target" "$mountpoint" || fail 'mount failed'
echo NIRVUX_WAITING_ROOTFS_PORT_19793
/bin/busybox nc -l -s 169.254.1.1 -p 19793 < /dev/null > "$archive" || fail 'transfer failed'
actual=$(sha256sum "$archive" | cut -d ' ' -f1)
[ "$actual" = "$NIRVUX_ROOTFS_SHA256" ] || fail "rootfs hash mismatch: $actual"
tar -xzf "$archive" -C "$mountpoint" || fail 'rootfs extraction failed'
rm -f "$archive"
[ "$(cat "$mountpoint/etc/b8000-emmc-root-id")" = B8000-F-EMMCROOT-v1 ] || fail 'root marker missing'
[ -x "$mountpoint/init" ] || fail 'stage2 init missing'
sync
umount "$mountpoint" || fail 'unmount failed'
e2fsck -fn "$target" || fail 'ext4 check failed'
echo NIRVUX_EMMC_ROOT_INSTALLED
