#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Fetch pinned upstream projects and apply the B8000-F source changes.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
work=$repo/build/sources
mkdir -p "$work"
fetch() {
    name=$1 url=$2 commit=$3
    if [ ! -d "$work/$name/.git" ]; then
        git clone --filter=blob:none "$url" "$work/$name"
    fi
    actual=$(git -C "$work/$name" rev-parse HEAD)
    if [ "$actual" != "$commit" ]; then
        git -C "$work/$name" fetch origin "$commit"
        git -C "$work/$name" checkout --detach "$commit"
    fi
    [ "$(git -C "$work/$name" rev-parse HEAD)" = "$commit" ]
}
fetch kernel "${NIRVUX_KERNEL_URL:-https://github.com/TeamYogaBlade2/linux.git}" df53029131d4af964c52f26f2394d067632c2915
fetch port "${NIRVUX_PORT_URL:-https://github.com/haltia-de/device-lenovo-b8000h.git}" c75b2b8cd27712f2173ef34d7cc77d66a803d0ae
fetch da-boot "${NIRVUX_DA_BOOT_URL:-https://github.com/TeamYogaBlade2/da-boot.c.git}" 9d8f44ef84716bc599e10f27b75ab6587ed00d9d
fetch mtkclient "${NIRVUX_MTKCLIENT_URL:-https://github.com/bkerler/mtkclient.git}" f591dcffa90684ea6e6973c373dd06a8a0a5c640
if [ ! -e "$work/.nirvux-patched" ]; then
    git -C "$work/kernel" apply --check "$repo/kernel/patches/0001-b8000-f-platform.patch"
    git -C "$work/da-boot" apply --check "$repo/boot/da-boot-arm-preloader.patch"
    git -C "$work/kernel" apply "$repo/kernel/patches/0001-b8000-f-platform.patch"
    git -C "$work/da-boot" apply "$repo/boot/da-boot-arm-preloader.patch"
    cp -a "$repo/kernel/overlay/." "$work/kernel/"
    cp "$repo/kernel/b8000-f.config" "$work/kernel/.config"
    touch "$work/.nirvux-patched"
fi
echo "Sources prepared in $work"
