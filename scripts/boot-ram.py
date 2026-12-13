#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Load the installer boot image in RAM through da-boot; never flash eMMC."""

import argparse
from pathlib import Path
import subprocess
import time

REPO = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--adb-reboot', action='store_true', help='reboot a single attached Android device')
    p.add_argument('--timeout', type=int, default=180,
                   help='seconds to wait for the preloader (default: 180)')
    p.add_argument('--emmc-root', action='store_true',
                   help='load eMMC boot image in RAM to test an already installed p20 root')
    p.add_argument('--sd-install', action='store_true',
                   help='boot the guided microSD installer in RAM')
    p.add_argument('--sd-root', action='store_true',
                   help='boot the previously installed microSD rootfs without erasing it')
    args = p.parse_args()
    if args.timeout < 1:
        p.error('--timeout must be positive')
    if sum((args.emmc_root, args.sd_install, args.sd_root)) > 1:
        p.error('boot modes are mutually exclusive')
    name = ('nirvux-sd-root-ram.img' if args.sd_root else
            'nirvux-sd-installer-ram.img' if args.sd_install else
            'nirvux-emmc.img' if args.emmc_root else 'nirvux-installer-ram.img')
    image = REPO / 'build/images' / name
    loader = REPO / 'build/loader/da-boot'
    payload = REPO / 'build/loader/payload.bin'
    preloader = REPO / 'inputs/preloader.bin'
    lk = REPO / 'inputs/lk.bin'
    for path in (image, loader, payload, preloader, lk):
        if not path.is_file():
            raise SystemExit(f'Missing {path}')
    if image.stat().st_size > 0x600000:
        raise SystemExit('RAM boot image exceeds 6 MiB')
    command = [str(loader), '-p', str(preloader), '-l', str(lk),
               '-i', f'{image}@0x85000000', '--payload', str(payload),
               '--dram-size-per-rank', '0x20000000', '--dram-ranks', '2', 'lk']
    log = REPO / 'build/boot-ram.log'
    with log.open('w') as stream:
        proc = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT)
        if args.adb_reboot:
            time.sleep(2)
            if proc.poll() is not None:
                raise SystemExit(f'da-boot exited early; see {log}')
            devices = subprocess.check_output(['adb', 'devices'], text=True)
            active = [line.split()[0] for line in devices.splitlines() if '\tdevice' in line]
            if len(active) != 1:
                proc.terminate()
                raise SystemExit('Expected exactly one authorized Android ADB device')
            subprocess.run(['adb', '-s', active[0], 'reboot'], check=True)
        else:
            print('Listener armed. Connect or reboot the powered-off tablet now.', flush=True)
        try:
            result = proc.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            proc.terminate()
            raise SystemExit(f'Timed out; see {log}') from None
    if result:
        raise SystemExit(f'da-boot exit {result}; see {log}')
    print(f'RAM boot sent; see {log}')


if __name__ == '__main__':
    main()
