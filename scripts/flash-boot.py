#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read, write and verify only BOOTIMG with a matching MediaTek eMMC CID."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / 'build'
STATE = BUILD / 'flash'
IMAGE = BUILD / 'images/nirvux-bootimg-padded.img'
PRIVATE_DA = REPO / 'inputs/MTK_AllInOne_DA_mt6590.bin'
PINNED_DA = BUILD / 'sources/mtkclient/mtkclient/Loader/MTK_AllInOne_DA_mt6590.bin'
DA = PRIVATE_DA if PRIVATE_DA.is_file() else PINNED_DA
MTK = BUILD / 'sources/mtkclient/mtk.py'
PYTHON = BUILD / 'mtk-venv/bin/python'
SIZE = 0x600000


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def expected_cid() -> str:
    config = (REPO / 'config/device.env').read_text()
    found = re.search(r'^NIRVUX_EMMC_CID=([0-9a-f]{32})$', config, re.M)
    if not found:
        raise SystemExit('Missing NIRVUX_EMMC_CID in config/device.env')
    raw = bytes.fromhex(found.group(1))
    # MTKClient prints four swapped 32-bit words for this controller.
    return (raw[4:8] + raw[0:4] + raw[12:16] + raw[8:12]).hex()


def call(name: str, *args: str) -> str:
    command = [str(PYTHON), str(MTK), *args, '--loader', str(DA)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180)
    output = result.stdout + result.stderr
    (STATE / (name + '.log')).write_text(output)
    if result.returncode:
        raise SystemExit(f'MTKClient failed ({result.returncode}); see build/flash/{name}.log')
    cid = expected_cid()
    if f'm_emmc_cid = {cid}' not in output:
        raise SystemExit(f'eMMC CID was not confirmed; see build/flash/{name}.log')
    return output


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('check', 'read-current', 'write', 'verify'))
    p.add_argument('--execute', action='store_true', help='required for BOOTIMG write')
    args = p.parse_args()
    prerequisites = (IMAGE,) if args.action == 'check' else (IMAGE, DA, MTK, PYTHON)
    for path in prerequisites:
        if not path.is_file():
            raise SystemExit(f'Missing {path}')
    candidate = IMAGE.read_bytes()
    if len(candidate) != SIZE or candidate[:8] != b'ANDROID!':
        raise SystemExit('Invalid or wrong-sized candidate BOOTIMG')
    candidate_hash = sha(IMAGE)
    STATE.mkdir(parents=True, exist_ok=True)
    if args.action == 'check':
        print(f'BOOTIMG_PRECHECK_OK size={SIZE} sha256={candidate_hash} DA_CID={expected_cid()}')
        return
    record_path = STATE / 'preflash.json'
    if args.action == 'read-current':
        current = STATE / 'preflash-bootimg.img'
        call('read-current', 'r', 'bootimg', str(current))
        if current.stat().st_size != SIZE or current.read_bytes()[:8] != b'ANDROID!':
            raise SystemExit('Unexpected current BOOTIMG size or header')
        record_path.write_text(json.dumps({
            'cid': expected_cid(), 'current_sha256': sha(current),
            'candidate_sha256': candidate_hash, 'size': SIZE}, indent=2) + '\n')
        print(f'Current BOOTIMG read and kept locally in ignored {current}')
        return
    record = json.loads(record_path.read_text())
    if record != {'cid': expected_cid(),
                  'current_sha256': sha(STATE / 'preflash-bootimg.img'),
                  'candidate_sha256': candidate_hash, 'size': SIZE}:
        raise SystemExit('Preflash record, device identity or candidate changed')
    if args.action == 'write':
        if not args.execute:
            raise SystemExit('BOOTIMG write requires: write --execute')
        output = call('write', 'w', 'bootimg', str(IMAGE))
        if 'to sector 80896 with sector count 12288' not in output:
            raise SystemExit('Write completion was not confirmed; inspect build/flash/write.log')
        print('BOOTIMG write reported; run verify after reconnecting in preloader mode')
        return
    readback = STATE / 'postflash-bootimg.img'
    call('verify', 'r', 'bootimg', str(readback))
    if readback.stat().st_size != SIZE or sha(readback) != candidate_hash:
        raise SystemExit('BOOTIMG readback differs from candidate')
    print(f'BOOTIMG_READBACK_OK sha256={candidate_hash}')


if __name__ == '__main__':
    main()
