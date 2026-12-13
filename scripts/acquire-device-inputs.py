#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read the B8000-F build inputs over USB in preloader mode, without flashing."""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import time

REPO = Path(__file__).resolve().parent.parent
INPUTS = REPO / 'inputs'
BUILD = REPO / 'build'
MTK = BUILD / 'sources/mtkclient/mtk.py'
PYTHON = BUILD / 'mtk-venv/bin/python'
PINNED_DA = BUILD / 'sources/mtkclient/mtkclient/Loader/MTK_AllInOne_DA_mt6590.bin'
LENOVO_DA = INPUTS / 'MTK_AllInOne_DA_mt6590.bin'
CONFIG = REPO / 'config/device.env'
BOOT1_SIZE = 0x200000
UBOOT_SIZE = 0x60000
BOOTIMG_SIZE = 0x600000
ANDROID_SIZE = 0x40000000
# MediaTek DA sector numbers, not Linux /dev/mmcblk*pN start values.
PARTITIONS = {'UBOOT': (80128, 768), 'BOOTIMG': (80896, 12288),
              'ANDROID': (556032, 2097152)}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def prefix(path: Path, size: int) -> bytes:
    with path.open('rb') as stream:
        return stream.read(size)


def names() -> list[str]:
    result = []
    for line in (REPO / 'config/stock-firmware.sha256').read_text().splitlines():
        if line.strip():
            result.append(line.split(maxsplit=1)[1].strip())
    if len(result) != 6 or len(set(result)) != 6 or any('/' in n or n in ('.', '..') for n in result):
        raise SystemExit('Invalid firmware file list')
    return result


def normal_cid(log: Path) -> str:
    data = log.read_text(errors='replace')
    matches = {value.lower() for value in re.findall(
        r'\bm_emmc_cid\s*=\s*([0-9a-fA-F]{32})\b', data)}
    if len(matches) != 1:
        raise SystemExit(f'eMMC CID missing or ambiguous in {log}')
    raw = bytes.fromhex(matches.pop())
    # Legacy MTKClient prints pairs of 32-bit words in the opposite order.
    return (raw[4:8] + raw[0:4] + raw[12:16] + raw[8:12]).hex()


def require_partition(log: Path, partition: str, output: Path, size: int) -> None:
    if not output.is_file() or output.stat().st_size != size:
        raise SystemExit(f'{partition} read has wrong size; inspect {log}')
    sector, count = PARTITIONS[partition]
    message = log.read_text(errors='replace')
    pattern = rf'Dumped sector {sector} with sector count {count} as '
    if re.search(pattern, message) is None:
        raise SystemExit(f'{partition} layout/read confirmation missing in {log}')


def validate_boot_files(preloader: Path, lk: Path, boot: Path) -> None:
    if preloader.stat().st_size != BOOT1_SIZE or prefix(preloader, 9) != b'EMMC_BOOT':
        raise SystemExit('Invalid eMMC boot1/preloader image')
    if b'MTK_BLOADER_INFO' not in preloader.read_bytes():
        raise SystemExit('Preloader signature missing')
    if lk.stat().st_size != UBOOT_SIZE or prefix(lk, 4) != bytes.fromhex('88168858'):
        raise SystemExit('Invalid UBOOT/LK image')
    if boot.stat().st_size != BOOTIMG_SIZE:
        raise SystemExit('BOOTIMG partition size differs from the supported layout')
    with boot.open('rb') as stream:
        header = stream.read(64)
    if header[:8] != b'ANDROID!' or header[48:64].rstrip(b'\0') != b'249':
        raise SystemExit('BOOTIMG is not a B8000-F board 249 image')


def firmware_from_system(system: Path, destination: Path) -> dict[str, str]:
    destination.mkdir()
    result = {}
    for name in names():
        target = destination / name
        command = f'dump /etc/firmware/{name} {shlex.quote(str(target))}'
        proc = subprocess.run(['debugfs', '-R', command, str(system)],
                              capture_output=True, text=True, timeout=120)
        if proc.returncode or not target.is_file() or target.stat().st_size == 0:
            raise SystemExit(f'Cannot extract /etc/firmware/{name}: {proc.stderr.strip()}')
        result[name] = sha(target)
    return result


def verify_existing_firmware() -> None:
    manifest = INPUTS / 'firmware.sha256'
    if not manifest.is_file():
        raise SystemExit('--boot-only requires inputs/firmware.sha256 and six firmware files')
    entries = {}
    for line in manifest.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.strip()
        if name in entries or not re.fullmatch(r'[0-9a-f]{64}', digest):
            raise SystemExit('Invalid firmware manifest')
        entries[name] = digest
    if set(entries) != set(names()):
        raise SystemExit('Firmware manifest does not describe the six required files')
    for name in names():
        path = INPUTS / 'firmware' / name
        if not path.is_file() or sha(path) != entries[name]:
            raise SystemExit(f'Firmware is missing or changed: {name}')


def run_mtk(label: str, command: list[str], output: Path, log: Path, timeout: int) -> str:
    print(f'{label}: avvio del listener. Collega ora il tablet spento via USB.', flush=True)
    started = time.monotonic()
    with log.open('w') as stream:
        process = subprocess.Popen(command, cwd=log.parent, stdout=stream, stderr=subprocess.STDOUT,
                                   env={**os.environ, 'NO_COLOR': '1', 'TERM': 'dumb'})
        try:
            while True:
                try:
                    result = process.wait(timeout=10)
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() - started > timeout:
                        raise SystemExit(f'{label}: timeout; inspect {log}') from None
                    if output.is_file() and output.stat().st_size:
                        print(f'{label}: {output.stat().st_size // (1024 * 1024)} MiB letti', flush=True)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    if result:
        raise SystemExit(f'{label}: MTKClient exited {result}; inspect {log}')
    return normal_cid(log)


def reconnect() -> None:
    input('Scollega il tablet USB, spegnilo se si è avviato, poi premi Invio. '
          'Ricollegalo solo quando compare il prossimo listener... ')


def config_cid() -> str | None:
    if not CONFIG.exists():
        return None
    found = re.search(r'^NIRVUX_EMMC_CID=([0-9a-f]{32})$', CONFIG.read_text(), re.M)
    return found.group(1) if found else None


def output_paths(boot_only: bool) -> list[Path]:
    paths = [INPUTS / 'preloader.bin', INPUTS / 'lk.bin', INPUTS / 'device-boot.img',
             INPUTS / 'device-SHA256SUMS']
    if not boot_only:
        paths += [INPUTS / 'firmware.sha256'] + [INPUTS / 'firmware' / name for name in names()]
    return paths


def commit(stage: Path, cid: str, firmware_hashes: dict[str, str], boot_only: bool) -> None:
    existing = config_cid()
    if existing is not None and existing != cid:
        raise SystemExit('config/device.env belongs to another eMMC; no files were replaced')
    firmware_target = INPUTS / 'firmware'
    if not boot_only:
        firmware_target.mkdir(exist_ok=True)
        for name in names():
            os.replace(stage / 'firmware' / name, firmware_target / name)
        manifest = INPUTS / 'firmware.sha256'
        manifest.write_text(''.join(f'{firmware_hashes[name]}  {name}\n' for name in names()))
    for name in ('preloader.bin', 'lk.bin', 'device-boot.img'):
        os.replace(stage / name, INPUTS / name)
    outputs = [INPUTS / name for name in ('preloader.bin', 'lk.bin', 'device-boot.img')]
    (INPUTS / 'device-SHA256SUMS').write_text(
        ''.join(f'{sha(path)}  {path.name}\n' for path in outputs))
    CONFIG.write_text(f'NIRVUX_EMMC_CID={cid}\n')
    CONFIG.chmod(0o600)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--da', type=Path, help='override the selected MTK Download Agent')
    parser.add_argument('--boot-only', action='store_true',
                        help='skip the 1 GiB ANDROID partition when firmware is already available')
    parser.add_argument('--replace', action='store_true', help='replace existing local inputs for the same CID')
    parser.add_argument('--plan', action='store_true', help='show the USB reads without contacting the tablet')
    args = parser.parse_args()
    da = args.da or (LENOVO_DA if LENOVO_DA.is_file() else PINNED_DA)
    if args.plan:
        print('Read only: eMMC boot1 2 MiB; UBOOT 384 KiB; BOOTIMG 6 MiB' +
              ('; ANDROID 1 GiB (extract six firmware files)' if not args.boot_only else ''))
        print('Three preloader USB sessions' if not args.boot_only else 'Two preloader USB sessions')
        print(f'MTKClient: {MTK}\nDA: {da}\nPrivate output: {INPUTS}')
        return
    for tool in (MTK, PYTHON, da):
        if not tool.is_file():
            raise SystemExit(f'Missing {tool}; run sh scripts/setup-device-reader.sh first')
    if not args.boot_only and shutil.which('debugfs') is None:
        raise SystemExit('Missing debugfs (e2fsprogs) for extraction of Android firmware')
    INPUTS.mkdir(exist_ok=True)
    if args.boot_only:
        verify_existing_firmware()
    old = [str(path) for path in output_paths(args.boot_only) if path.exists()]
    if args.replace and old and config_cid() is None:
        raise SystemExit('Existing inputs have no recorded CID; move them aside before acquiring another tablet')
    if not args.replace:
        if config_cid() is not None:
            old.append(str(CONFIG))
        if old:
            raise SystemExit('Existing private inputs; use --replace for the same tablet: ' + ', '.join(old))
    if not args.boot_only and shutil.disk_usage(INPUTS).free < 2 * ANDROID_SIZE:
        raise SystemExit('At least 2 GiB free disk space is needed for the temporary SYSTEM read')
    log_root = BUILD / 'device-acquisition'
    log_root.mkdir(parents=True, exist_ok=True)
    logs = Path(tempfile.mkdtemp(prefix=datetime.now().strftime('%Y%m%d-%H%M%S-'),
                                 dir=log_root))
    print(f'Logs privati: {logs}\nNessun comando di scrittura verrà inviato al tablet.', flush=True)
    with tempfile.TemporaryDirectory(prefix='.acquire-', dir=INPUTS) as tmp:
        stage = Path(tmp)
        base = [str(PYTHON), str(MTK)]
        suffix = ['--loader', str(da)]
        boot1 = stage / 'preloader.bin'
        cid = run_mtk('Preloader', base + ['ro', '0x0', hex(BOOT1_SIZE), str(boot1),
                                          '--parttype', 'boot1'] + suffix,
                      boot1, logs / 'boot1.log', 240)
        validate_preloader = boot1.is_file() and boot1.stat().st_size == BOOT1_SIZE and prefix(boot1, 9) == b'EMMC_BOOT'
        if not validate_preloader:
            raise SystemExit('Invalid eMMC boot1 read')
        existing_cid = config_cid()
        if existing_cid is not None and existing_cid != cid:
            raise SystemExit('config/device.env belongs to another eMMC; no files were replaced')
        reconnect()
        lk = stage / 'lk.bin'
        boot = stage / 'device-boot.img'
        second = base + ['r', 'UBOOT,BOOTIMG', f'{lk},{boot}'] + suffix
        other_cid = run_mtk('UBOOT + BOOTIMG', second, boot, logs / 'boot.log', 240)
        if other_cid != cid:
            raise SystemExit('Different eMMC CID after reconnect; refusing to mix device inputs')
        require_partition(logs / 'boot.log', 'UBOOT', lk, UBOOT_SIZE)
        require_partition(logs / 'boot.log', 'BOOTIMG', boot, BOOTIMG_SIZE)
        validate_boot_files(boot1, lk, boot)
        firmware_hashes = {}
        if not args.boot_only:
            reconnect()
            system = stage / 'android.img'
            third = base + ['r', 'ANDROID', str(system)] + suffix
            other_cid = run_mtk('ANDROID', third, system, logs / 'android.log', 1800)
            if other_cid != cid:
                raise SystemExit('Different eMMC CID during Android read')
            require_partition(logs / 'android.log', 'ANDROID', system, ANDROID_SIZE)
            firmware_hashes = firmware_from_system(system, stage / 'firmware')
            known = {line.split(maxsplit=1)[1].strip(): line.split(maxsplit=1)[0]
                     for line in (REPO / 'config/stock-firmware.sha256').read_text().splitlines()}
            equal = all(firmware_hashes[name] == known[name] for name in names())
            print('Firmware identico alla release Lenovo verificata.' if equal else
                  'Firmware differente dalla release verificata; hash locali salvati in inputs/firmware.sha256.')
        commit(stage, cid, firmware_hashes, args.boot_only)
    print('Acquisizione completata. Input privati in inputs/; CID in config/device.env.')


if __name__ == '__main__':
    main()
