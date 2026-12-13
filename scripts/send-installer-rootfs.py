#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Send the small, verified Alpine installer rootfs to the RAM boot stage."""

import hashlib
from pathlib import Path
import socket
import time

REPO = Path(__file__).resolve().parent.parent


def main() -> None:
    path = REPO / 'build/installer-rootfs.tar.gz'
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    sums = (REPO / 'build/rootfs-SHA256SUMS').read_text()
    if f'{digest}  installer-rootfs.tar.gz' not in sums:
        raise SystemExit('Installer archive differs from build manifest')
    end = time.monotonic() + 90
    while True:
        try:
            conn = socket.create_connection(('169.254.1.1', 19790), timeout=5)
            break
        except OSError:
            if time.monotonic() >= end:
                raise SystemExit('RAM stage did not open port 19790') from None
            time.sleep(1)
    with conn:
        conn.sendall(data)
        conn.shutdown(socket.SHUT_WR)
    print(f'Installer rootfs sent: {len(data)} bytes, SHA-256 {digest}')
    with socket.create_connection(('169.254.1.1', 19791), timeout=10) as control:
        control.sendall(b'touch /go-switch\n')
        control.shutdown(socket.SHUT_WR)
    print('Switch to the RAM installer requested; wait for port 19792.')


if __name__ == '__main__':
    main()
