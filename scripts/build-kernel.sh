#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Build zImage, DTB and modules using the pinned kernel source.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
k=$repo/build/sources/kernel
[ -f "$repo/build/sources/.nirvux-patched" ] || { echo 'Run prepare-sources.sh first' >&2; exit 1; }
command -v clang >/dev/null
command -v make >/dev/null
jobs=${JOBS:-4}
make -C "$k" ARCH=arm LLVM=1 olddefconfig
make -C "$k" ARCH=arm LLVM=1 -j"$jobs" zImage dtbs modules
make -C "$k" ARCH=arm LLVM=1 mediatek/mt6589-lenovo-b8000-f-emmc-gauge-sd.dtb
mkdir -p "$repo/build/modules" "$repo/build/external-modules"
cp "$repo/kernel/external/"*.c "$repo/kernel/external/Makefile" "$repo/build/external-modules/"
make -C "$k" ARCH=arm LLVM=1 M="$repo/build/external-modules" modules
for name in wmt cfg80211 wlan_mt6628 rfkill bluetooth bt_mt6628 \
            ecc kpp ecdh_generic libaes bq27xxx_battery \
            bq27xxx_battery_i2c b8000-bc11-probe; do
    file=$(find "$k" "$repo/build/external-modules" -name "$name.ko" -print -quit)
    [ -n "$file" ] || { echo "Missing kernel module: $name" >&2; exit 1; }
    cp "$file" "$repo/build/modules/$name.ko"
done
cp "$k/arch/arm/boot/zImage" "$repo/build/zImage"
cp "$k/arch/arm/boot/dts/mediatek/mt6589-lenovo-b8000-f-emmc-gauge.dtb" "$repo/build/b8000-f.dtb"
cp "$k/arch/arm/boot/dts/mediatek/mt6589-lenovo-b8000-f-emmc-gauge-sd.dtb" "$repo/build/b8000-f-sd.dtb"
make -s -C "$k" ARCH=arm LLVM=1 kernelrelease > "$repo/build/kernelrelease"
(cd "$repo/build/modules" && sha256sum ./*.ko > SHA256SUMS)
echo "Kernel built: $(cat "$repo/build/kernelrelease")"
