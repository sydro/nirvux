#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Build a small RAM installer and the complete eMMC rootfs from Alpine ARMv7.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
base=$repo/inputs/alpine-minirootfs-3.24.4-armv7.tar.gz
expected=2054061dafea7fe4cd38015701ee77119e780dd0382d0c32fad56986fe31b699
[ -f "$base" ] || { echo "Missing $base" >&2; exit 1; }
actual=$(sha256sum "$base" | cut -d ' ' -f1)
[ "$actual" = "$expected" ] || { echo "Alpine minirootfs hash mismatch: $actual" >&2; exit 1; }
[ -d "$repo/build/modules" ] || { echo 'Build kernel and modules first' >&2; exit 1; }
[ -f "$repo/build/ui/SHA256SUMS" ] || { echo 'Build ARMv7 UI components first' >&2; exit 1; }
[ ! -e "$repo/build/installer-root" ] && [ ! -e "$repo/build/system-root" ] || {
    echo 'Root build directories already exist; use a clean build directory' >&2; exit 1;
}
mkdir -p "$repo/build/installer-root" "$repo/build/system-root"
tar -xzf "$base" -C "$repo/build/installer-root" --no-same-owner
tar -xzf "$base" -C "$repo/build/system-root" --no-same-owner
docker run --rm -v "$repo:/work" -w /work alpine:3.24 \
    sh /work/scripts/apk-and-finalize.sh
echo "Rootfs archives: $repo/build/installer-rootfs.tar.gz and system-rootfs.tar.gz"
