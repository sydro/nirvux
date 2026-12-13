#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Send the eMMC installer command and rootfs over USB ECM."""

import argparse
import hashlib
from pathlib import Path
import re
import socket
import time

REPO = Path(__file__).resolve().parent.parent
ADDRESS = '169.254.1.1'


def connect(port: int, timeout: int = 90) -> socket.socket:
    end = time.monotonic() + timeout
    while True:
        try:
            return socket.create_connection((ADDRESS, port), timeout=5)
        except OSError:
            if time.monotonic() >= end:
                raise SystemExit(f'USB ECM port {port} did not open') from None
            time.sleep(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='format p20 and install')
    args = parser.parse_args()
    config = (REPO / 'config/device.env').read_text()
    match = re.search(r'^NIRVUX_EMMC_CID=([0-9a-f]{32})$', config, re.M)
    if not match:
        raise SystemExit('config/device.env needs NIRVUX_EMMC_CID')
    rootfs = REPO / 'build/system-rootfs.tar.gz'
    digest = hashlib.sha256(rootfs.read_bytes()).hexdigest()
    prefix = f'NIRVUX_EMMC_CID={match.group(1)} NIRVUX_ROOTFS_SHA256={digest} '
    mode = '--execute' if args.execute else '--check'
    command = prefix + '/usr/local/sbin/nirvux-install-emmc ' + mode + '\n'
    with connect(19792) as control:
        control.sendall(command.encode('ascii'))
        control.shutdown(socket.SHUT_WR)
        if args.execute:
            with connect(19793) as transfer, rootfs.open('rb') as source:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    transfer.sendall(block)
                transfer.shutdown(socket.SHUT_WR)
        output = bytearray()
        while chunk := control.recv(65536):
            output.extend(chunk)
    print(output.decode(errors='replace'))
    expected = 'NIRVUX_EMMC_ROOT_INSTALLED' if args.execute else 'NIRVUX_INSTALL_CHECK_OK'
    if expected not in output.decode(errors='replace'):
        raise SystemExit('Installer did not report success')


if __name__ == '__main__':
    main()
