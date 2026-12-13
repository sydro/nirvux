#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Runs as root inside alpine:3.24 with the repository mounted at /work.
set -eu
cp /work/config/apk-keys/*.rsa.pub /etc/apk/keys/
apk add --no-cache python3 glib tar
for root in installer-root system-root; do
    mkdir -p "/work/build/$root/etc/apk"
    mkdir -p "/work/build/$root/etc/apk/keys"
    cp /work/config/apk-keys/*.rsa.pub "/work/build/$root/etc/apk/keys/"
    printf '%s\n' \
      'https://dl-cdn.alpinelinux.org/alpine/v3.24/main' \
      'https://dl-cdn.alpinelinux.org/alpine/v3.24/community' \
      > "/work/build/$root/etc/apk/repositories"
done
apk --arch armv7 --root /work/build/installer-root --no-scripts \
    add --no-cache e2fsprogs
apk --arch armv7 --root /work/build/system-root --no-scripts \
    add --no-cache alpine-base eudev phosh phoc squeekboard elogind seatd \
    weston weston-backend-drm weston-shell-desktop font-dejavu \
    dbus bluez bluez-openrc networkmanager networkmanager-cli \
    networkmanager-wifi wpa_supplicant pulseaudio pulseaudio-alsa \
    python3 py3-gobject3 at-spi2-core gtk+3.0 shared-mime-info \
    alsa-utils tzdata
python3 /work/scripts/finalize-rootfs.py
cd /work/build/installer-root
tar --numeric-owner --owner=0 --group=0 -czf /work/build/installer-rootfs.tar.gz .
cd /work/build/system-root
tar --numeric-owner --owner=0 --group=0 -czf /work/build/system-rootfs.tar.gz .
cd /work/build
sha256sum installer-rootfs.tar.gz system-rootfs.tar.gz > rootfs-SHA256SUMS
