#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reject private inputs or generated artifacts from the Git publication set."""

from pathlib import Path
import re
import subprocess

REPO = Path(__file__).resolve().parent.parent
blocked_parts = {'inputs', 'build', 'backup', 'backups', '__pycache__'}
blocked_names = {'device.env', '.env', 'id_rsa', 'preflash-bootimg.img',
                 '.state', 'hwparam.json'}
blocked_suffixes = {'.log', '.pyc', '.pem', '.p12', '.key'}
private_pattern = re.compile(rb'NIRVUX_EMMC_CID=[0-9a-f]{32}|/' +
                             rb'home/[^/\s]+/|backup-b8000-[0-9]{8}/')


def main() -> None:
    raw = subprocess.check_output(
        ['git', '-C', str(REPO), 'ls-files', '-z', '--cached', '--others',
         '--exclude-standard'])
    paths = [Path(p.decode()) for p in raw.split(b'\0') if p]
    problems = []
    for relative in paths:
        file = REPO / relative
        if blocked_parts.intersection(relative.parts):
            problems.append(f'private directory: {relative}')
        if relative.name in blocked_names or relative.suffix in blocked_suffixes:
            problems.append(f'private/generated file: {relative}')
        if file.is_symlink():
            target = file.resolve()
            if not target.is_relative_to(REPO):
                problems.append(f'external symlink: {relative}')
        if file.is_file() and file.stat().st_size <= 10_000_000:
            data = file.read_bytes()
            if private_pattern.search(data):
                problems.append(f'private identifier or path: {relative}')
    if problems:
        raise SystemExit('\n'.join(problems))
    print(f'PUBLICATION_CHECK_OK {len(paths)} files; inputs and build outputs excluded')


if __name__ == '__main__':
    main()
