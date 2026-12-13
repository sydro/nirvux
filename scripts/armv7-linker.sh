#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Link Rust binaries for Alpine's armv7-alpine-linux-musleabihf target.
set -eu
sysroot=${B8000_ARM_SYSROOT:-/sysroot}
gcc_libdir=$(dirname "$(find "$sysroot/usr/lib/gcc" -name crtbeginT.o | head -1)")
exec clang --target=armv7-alpine-linux-musleabihf \
	--sysroot="$sysroot" -B"$gcc_libdir" -L"$gcc_libdir" \
	-fuse-ld=lld "$@"
