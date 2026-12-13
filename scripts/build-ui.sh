#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Cross-compile the ARMv7 Phosh/GTK modules and Rust utilities.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=$repo/build/ui
mkdir -p "$out"
sysroot=${B8000_ARM_SYSROOT:-/sysroot}
gcc_dir=$(dirname "$(find "$sysroot/usr/lib/gcc" -name crtbeginT.o -print -quit)")
cc() {
    clang --target=armv7-alpine-linux-musleabihf --sysroot="$sysroot" \
        -B"$gcc_dir" -L"$gcc_dir" -fuse-ld=lld "$@"
}
for kind in cpu ram; do
    cc -O2 -fPIC -shared -Wall -Wextra -Werror \
        -I"$sysroot/usr/include/glib-2.0" \
        -I"$sysroot/usr/lib/glib-2.0/include" \
        -o "$out/libphosh-plugin-b8000-$kind-percent-status-icon.so" \
        "$repo/runtime/$kind-percent-status-icon.c" \
        -l:libgio-2.0.so.0 -l:libgobject-2.0.so.0 \
        -l:libglib-2.0.so.0 -l:libgtk-3.so.0
done
cc -O2 -fPIC -shared -Wall -Wextra -Werror \
    -Wl,-soname,libsqueekboard-hide.so \
    -o "$out/libsqueekboard-hide.so" \
    "$repo/runtime/squeekboard-hide-module.c" \
    -l:libgtk-3.so.0 -l:libgobject-2.0.so.0 -l:libglib-2.0.so.0

export B8000_ARM_SYSROOT="$sysroot"
export CARGO_TARGET_ARMV7_ALPINE_LINUX_MUSLEABIHF_LINKER="$repo/scripts/armv7-linker.sh"
export PKG_CONFIG_ALLOW_CROSS=1
export PKG_CONFIG_SYSROOT_DIR="$sysroot"
export PKG_CONFIG_LIBDIR="$sysroot/usr/lib/pkgconfig:$sysroot/usr/share/pkgconfig"
export CARGO_HOME="$repo/build/cargo-home"
export CARGO_TARGET_DIR="$repo/build/cargo-target"
rustc --edition=2024 --target armv7-alpine-linux-musleabihf \
    -C linker="$repo/scripts/armv7-linker.sh" -C opt-level=s \
    -C panic=abort -C strip=symbols \
    -o "$out/b8000-powerd" "$repo/runtime/b8000-powerd.rs"
cargo build --manifest-path "$repo/apps/wayland-ui/Cargo.toml" \
    --target armv7-alpine-linux-musleabihf --release --locked
cp "$CARGO_TARGET_DIR/armv7-alpine-linux-musleabihf/release/b8000-wayland-ui" \
    "$out/b8000-wayland-ui"
(cd "$out" && sha256sum ./*.so b8000-powerd b8000-wayland-ui > SHA256SUMS)
echo 'ARMv7 UI components built from source'
