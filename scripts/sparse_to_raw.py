#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Expand an Android sparse image, checking every chunk and output size."""

import argparse
import struct
from pathlib import Path


def copy_bytes(source, target, count):
    while count:
        data = source.read(min(count, 1024 * 1024))
        if not data:
            raise ValueError("truncated sparse image")
        target.write(data)
        count -= len(data)


def expand(source_path, target_path):
    with source_path.open("rb") as source, target_path.open("wb") as target:
        header = source.read(28)
        if len(header) != 28:
            raise ValueError("truncated sparse header")
        magic, major, minor, file_header_size, chunk_header_size, block_size, blocks, chunks, _ = struct.unpack(
            "<IHHHHIIII", header
        )
        if magic != 0xED26FF3A or major != 1 or file_header_size < 28 or chunk_header_size < 12:
            raise ValueError("unsupported sparse header")
        if block_size == 0 or block_size % 4:
            raise ValueError("invalid block size")
        source.seek(file_header_size)
        written = 0
        for index in range(chunks):
            chunk_header = source.read(chunk_header_size)
            if len(chunk_header) != chunk_header_size:
                raise ValueError(f"truncated chunk header {index}")
            kind, _, chunk_blocks, total_size = struct.unpack_from("<HHII", chunk_header)
            payload_size = total_size - chunk_header_size
            data_size = chunk_blocks * block_size
            if total_size < chunk_header_size or written + data_size > blocks * block_size:
                raise ValueError(f"invalid chunk length {index}")
            if kind == 0xCAC1:  # raw
                if payload_size != data_size:
                    raise ValueError(f"invalid raw chunk {index}")
                copy_bytes(source, target, data_size)
            elif kind == 0xCAC2:  # fill
                if payload_size != 4:
                    raise ValueError(f"invalid fill chunk {index}")
                pattern = source.read(4)
                if len(pattern) != 4:
                    raise ValueError(f"truncated fill chunk {index}")
                repeated = pattern * (min(data_size, 1024 * 1024) // 4)
                remaining = data_size
                while remaining:
                    part = repeated[:remaining]
                    target.write(part)
                    remaining -= len(part)
            elif kind == 0xCAC3:  # don't care: sparse hole reads as zero
                if payload_size:
                    raise ValueError(f"invalid hole chunk {index}")
                target.seek(data_size, 1)
            elif kind == 0xCAC4:  # chunk checksum, no output blocks
                if payload_size != 4 or data_size:
                    raise ValueError(f"invalid checksum chunk {index}")
                if len(source.read(4)) != 4:
                    raise ValueError(f"truncated checksum chunk {index}")
            else:
                raise ValueError(f"unknown chunk kind {kind:#x}")
            written += data_size
        if written != blocks * block_size or source.read(1):
            raise ValueError("sparse image length mismatch")
        target.truncate(written)
    print(f"Expanded {source_path} to {target_path}: {written} bytes, {chunks} chunks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    # CRC chunks are skipped, after validating their length.
    expand(args.source, args.target)
