#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rasterize ASCII glyphs from DejaVu Sans Mono for the Nirvux UI.

The source font is covered by the Bitstream Vera / DejaVu notice in
../../LICENSES/DejaVu.txt. This script's license does not relicense the font.
"""

import argparse
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
DEFAULT_FONT = Path('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf')
SOURCE_SHA256 = 'c805f9436dbc268644c1d9584f01a601a653e028e08fd74b9b949f6cf8304d88'
OUTPUT_SHA256 = 'b27c6f7c05001e2098f5a7234621b3f9d35da92cdfad8cc8476e0a2e0bfcab59'
CELL_W, CELL_H = 14, 24


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', type=Path, default=DEFAULT_FONT)
    parser.add_argument('--output', type=Path, default=HERE / 'font.bin')
    args = parser.parse_args()

    digest = hashlib.sha256(args.font.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise SystemExit(f'Unexpected DejaVu font SHA-256: {digest}')

    font = ImageFont.truetype(str(args.font), 20)
    atlas = bytearray()
    for code in range(32, 127):
        letter = chr(code)
        box = font.getbbox(letter)
        width, height = box[2] - box[0], box[3] - box[1]
        x = (CELL_W - width) // 2 - box[0]
        y = (CELL_H - height) // 2 - box[1]
        image = Image.new('L', (CELL_W, CELL_H), 0)
        ImageDraw.Draw(image).text((x, y), letter, font=font, fill=255)
        atlas.extend(1 if value >= 96 else 0 for value in image.get_flattened_data())

    actual = hashlib.sha256(atlas).hexdigest()
    if actual != OUTPUT_SHA256:
        raise SystemExit(f'Rasterizer output differs from tracked font: {actual}')
    args.output.write_bytes(atlas)
    print(f'{args.output}: {len(atlas)} bytes; SHA-256 {actual}')


if __name__ == '__main__':
    main()
