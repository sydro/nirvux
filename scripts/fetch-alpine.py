#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fetch the pinned Alpine ARMv7 minirootfs and verify its SHA-256."""

import hashlib
from pathlib import Path
import urllib.request

REPO = Path(__file__).resolve().parent.parent
NAME = 'alpine-minirootfs-3.24.4-armv7.tar.gz'
URL = 'https://dl-cdn.alpinelinux.org/alpine/v3.24/releases/armv7/' + NAME
SHA256 = '2054061dafea7fe4cd38015701ee77119e780dd0382d0c32fad56986fe31b699'


def main() -> None:
    dest = REPO / 'inputs' / NAME
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        with urllib.request.urlopen(URL, timeout=30) as source, dest.open('wb') as target:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                target.write(block)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    if digest != SHA256:
        raise SystemExit(f'Minirootfs hash mismatch: {digest}')
    print(f'{NAME}: SHA-256 OK')


if __name__ == '__main__':
    main()
