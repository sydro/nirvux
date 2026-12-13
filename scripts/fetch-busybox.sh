#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Extract Alpine's signed ARMv7 busybox-static package into ignored build/.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
mkdir -p "$repo/build"
docker run --rm -v "$repo/config/apk-keys:/keys:ro" -v "$repo/build:/out" \
    alpine:3.24 sh -eu -c '
        cp /keys/*.rsa.pub /etc/apk/keys/
        apk --arch armv7 fetch -o /tmp busybox-static >/dev/null
        tar -xOzf /tmp/busybox-static-*.apk bin/busybox.static > /out/busybox-armv7-static
    '
actual=$(sha256sum "$repo/build/busybox-armv7-static" | cut -d ' ' -f1)
expected=6f759052aea6ac83915607c643cfdcab51d24f49ac8eef1f54d72ca78ba776e5
[ "$actual" = "$expected" ] || { echo "BusyBox hash mismatch: $actual" >&2; exit 1; }
echo 'Alpine ARMv7 BusyBox static verified'
