#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Extract only required files from a user-provided Lenovo B8000-F ZIP."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

from sparse_to_raw import expand

REPO = Path(__file__).resolve().parent.parent
INPUTS = REPO / 'inputs'


def copy_member(archive: zipfile.ZipFile, member: str, dest: Path) -> None:
    with archive.open(member) as source, dest.open('wb') as target:
        shutil.copyfileobj(source, target, 1024 * 1024)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lenovo_zip', type=Path)
    parser.add_argument('--da-only', action='store_true',
                        help='extract only the tested host Download Agent')
    args = parser.parse_args()
    INPUTS.mkdir(exist_ok=True)
    with zipfile.ZipFile(args.lenovo_zip) as archive:
        names = archive.namelist()
        def find(suffix: str) -> str:
            matches = [name for name in names if name.endswith('/Firmware/' + suffix)]
            if len(matches) != 1:
                raise SystemExit(f'Expected one Firmware/{suffix} in ZIP')
            return matches[0]
        da = INPUTS / 'MTK_AllInOne_DA_mt6590.bin'
        matches = [name for name in names if name.endswith('/MTK_AllInOne_DA.bin')]
        if len(matches) != 1:
            raise SystemExit('Expected one MTK_AllInOne_DA.bin in ZIP')
        copy_member(archive, matches[0], da)
        if hashlib.sha256(da.read_bytes()).hexdigest() != '4e4a2c95cc0110c9f5380d6c2c982548398f1b636ae12d55617c1db928cfc366':
            raise SystemExit('Download Agent checksum mismatch')
        if args.da_only:
            print('Tested Download Agent extracted into ignored inputs/')
            return
        copy_member(archive, find('boot.img'), INPUTS / 'reference-boot-141219.img')
        with tempfile.TemporaryDirectory(dir=INPUTS) as tmp:
            sparse = Path(tmp) / 'system.img'
            raw = Path(tmp) / 'system.raw'
            copy_member(archive, find('system.img'), sparse)
            with sparse.open('rb') as source:
                magic = source.read(4)
            if magic == bytes.fromhex('3aff26ed'):
                expand(sparse, raw)
            else:
                raw = sparse
            firmware = INPUTS / 'firmware'
            firmware.mkdir(exist_ok=True)
            for line in (REPO / 'config/stock-firmware.sha256').read_text().splitlines():
                digest, name = line.split(maxsplit=1)
                name = name.strip()
                dest = firmware / name
                command = ['debugfs', '-R', f'dump /etc/firmware/{name} {dest}', str(raw)]
                subprocess.run(command, capture_output=True, text=True, check=True)
                if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
                    raise SystemExit(f'Firmware checksum mismatch: {name}')
        (INPUTS / 'firmware.sha256').write_bytes(
            (REPO / 'config/stock-firmware.sha256').read_bytes())
    print('Reference BOOTIMG, tested Download Agent and six MT6628 files extracted into ignored inputs/')
    print('Provide the live tablet BOOTIMG separately for the image build.')
    print('The ZIP preloader may differ from the live tablet; do not assume it matches.')


if __name__ == '__main__':
    main()
