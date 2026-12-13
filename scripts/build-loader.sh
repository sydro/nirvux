#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Build the patched host-side da-boot and its ARM payload.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
src=$repo/build/sources/da-boot
[ -f "$repo/build/sources/.nirvux-patched" ] || { echo 'Run prepare-sources.sh first' >&2; exit 1; }
rm -f "$src/da-boot"
make -C "$src" -j"${JOBS:-4}" LDFLAGS='-static -lcapstone'
mkdir -p "$repo/build/loader"
cp "$src/da-boot" "$repo/build/loader/da-boot"
if readelf -l "$repo/build/loader/da-boot" | grep -q INTERP; then
    echo 'Host loader must not require a container-specific ELF interpreter' >&2
    exit 1
fi
payload=$(find "$src/payload" -maxdepth 1 -type f -name '*.bin' -print -quit)
[ -n "$payload" ] || { echo 'da-boot ARM payload missing' >&2; exit 1; }
cp "$payload" "$repo/build/loader/payload.bin"
(cd "$repo/build/loader" && sha256sum da-boot payload.bin > SHA256SUMS)
echo 'da-boot and payload built'
