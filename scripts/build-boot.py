#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Package the built kernel into RAM and eMMC MediaTek boot images."""

import gzip
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / 'build'
OUT = BUILD / 'images'
PAGE = 2048
PARTITION_SIZE = 0x600000
BUSYBOX_SHA256 = '6f759052aea6ac83915607c643cfdcab51d24f49ac8eef1f54d72ca78ba776e5'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def settings() -> str:
    path = REPO / 'config/device.env'
    for line in path.read_text().splitlines():
        if line.startswith('NIRVUX_EMMC_CID='):
            cid = line.partition('=')[2].strip()
            if len(cid) == 32 and all(c in '0123456789abcdef' for c in cid):
                return cid
    raise SystemExit('Set NIRVUX_EMMC_CID in config/device.env')


def mtk(payload: bytes, label: str) -> bytes:
    header = bytearray(b'\xff' * 512)
    struct.pack_into('<II', header, 0, 0x58881688, len(payload))
    header[8:40] = label.encode('ascii').ljust(32, b'\0')
    return bytes(header) + payload


def ramdisk(init: bytes, stage2: bytes) -> bytes:
    busybox = (BUILD / 'busybox-armv7-static').read_bytes()
    if sha(busybox) != BUSYBOX_SHA256:
        raise SystemExit('BusyBox hash mismatch')
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        root = Path(temp)
        (root / 'bin').mkdir()
        (root / 'init').write_bytes(init)
        (root / 'stage2-init').write_bytes(stage2)
        (root / 'bin/busybox').write_bytes(busybox)
        for path in ('init', 'stage2-init', 'bin/busybox'):
            (root / path).chmod(0o755)
        names = [b'.'] + sorted(('./' + str(p.relative_to(root))).encode()
                               for p in root.rglob('*'))
        archive = subprocess.run(
            ['cpio', '--null', '-o', '--format=newc', '--owner=0:0'],
            cwd=root, input=b'\0'.join(names) + b'\0',
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    return mtk(gzip.compress(archive, compresslevel=9, mtime=0), 'ROOTFS')


def boot_image(kernel: bytes, ramdisk_data: bytes, stock: bytes) -> bytes:
    header = bytearray(PAGE)
    header[:8] = b'ANDROID!'
    struct.pack_into('<IIIIIIIII', header, 8,
                     len(kernel), 0x10008000,
                     len(ramdisk_data), 0x11000000,
                     0, 0x10f00000, 0x10000100, PAGE, 0)
    header[48:64] = b'249' + bytes(13)
    digest = hashlib.sha1()
    for part in (kernel, ramdisk_data, b''):
        digest.update(part)
        digest.update(struct.pack('<I', len(part)))
    header[576:596] = digest.digest()
    image = bytes(header) + kernel
    image += bytes((-len(image)) % PAGE)
    image += ramdisk_data
    image += bytes((-len(image)) % PAGE)
    if len(image) > PARTITION_SIZE:
        raise SystemExit(f'Boot image too large: {len(image)} > {PARTITION_SIZE}')
    for offset in (12, 20, 28, 32, 36):
        if image[offset:offset+4] != stock[offset:offset+4]:
            raise SystemExit(f'Stock boot header mismatch at offset {offset}')
    if image[48:64] != stock[48:64]:
        raise SystemExit('Board ID differs from stock boot image')
    return image


def main() -> None:
    cid = settings()
    stock_path = Path(os.environ.get('NIRVUX_STOCK_BOOT', REPO / 'inputs/device-boot.img'))
    stock = stock_path.read_bytes()
    if stock[:8] != b'ANDROID!' or len(stock) < PAGE:
        raise SystemExit('Invalid stock boot image')
    archive = (BUILD / 'installer-rootfs.tar.gz').read_bytes()
    installer_hash = sha(archive)
    system_hash = sha_file(BUILD / 'system-rootfs.tar.gz')
    rootfs_sums = (BUILD / 'rootfs-SHA256SUMS').read_text().splitlines()
    if f'{system_hash}  system-rootfs.tar.gz' not in rootfs_sums:
        raise SystemExit('Full rootfs differs from build manifest')
    init_ram = (REPO / 'boot/init-ram').read_text().replace('@INSTALLER_SHA256@', installer_hash).encode()
    init_emmc = (REPO / 'boot/init-emmc').read_text().replace('@EMMC_CID@', cid).encode()
    zimage = (BUILD / 'zImage').read_bytes()
    dtb = (BUILD / 'b8000-f.dtb').read_bytes()
    sd_dtb = (BUILD / 'b8000-f-sd.dtb').read_bytes()
    kernel = mtk(zimage + dtb, 'KERNEL')
    sd_kernel = mtk(zimage + sd_dtb, 'KERNEL')
    sd_installer = (REPO / 'boot/stage2-sd-installer').read_text().replace(
        '@SYSTEM_SHA256@', system_hash).encode()
    OUT.mkdir(parents=True, exist_ok=True)
    outputs = {
        'nirvux-installer-ram.img': boot_image(kernel,
            ramdisk(init_ram, (REPO / 'boot/stage2-installer').read_bytes()), stock),
        'nirvux-sd-installer-ram.img': boot_image(sd_kernel,
            ramdisk(init_ram, sd_installer), stock),
        'nirvux-sd-root-ram.img': boot_image(sd_kernel,
            ramdisk((REPO / 'boot/init-sd').read_bytes(),
                    (REPO / 'boot/stage2').read_bytes()), stock),
        'nirvux-emmc.img': boot_image(kernel,
            ramdisk(init_emmc, (REPO / 'boot/stage2').read_bytes()), stock),
    }
    outputs['nirvux-bootimg-padded.img'] = outputs['nirvux-emmc.img'].ljust(PARTITION_SIZE, b'\0')
    for name, data in outputs.items():
        (OUT / name).write_bytes(data)
    with (OUT / 'SHA256SUMS').open('w') as f:
        for name, data in outputs.items():
            f.write(f'{sha(data)}  {name}\n')
    print(f'Boot images built: installer={len(outputs["nirvux-installer-ram.img"])} '
          f'sd_installer={len(outputs["nirvux-sd-installer-ram.img"])} '
          f'emmc={len(outputs["nirvux-emmc.img"])}')


if __name__ == '__main__':
    main()
