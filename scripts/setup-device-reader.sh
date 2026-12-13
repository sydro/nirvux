#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Install the pinned MTKClient CLI locally; no tablet access in this step.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
source_dir=$repo/build/sources/mtkclient
commit=f591dcffa90684ea6e6973c373dd06a8a0a5c640
mkdir -p "$repo/build/sources"
if [ ! -d "$source_dir/.git" ]; then
    git clone --filter=blob:none "${NIRVUX_MTKCLIENT_URL:-https://github.com/bkerler/mtkclient.git}" "$source_dir"
fi
if [ "$(git -C "$source_dir" rev-parse HEAD)" != "$commit" ]; then
    git -C "$source_dir" fetch origin "$commit"
    git -C "$source_dir" checkout --detach "$commit"
fi
[ "$(git -C "$source_dir" rev-parse HEAD)" = "$commit" ]
python3 -m venv "$repo/build/mtk-venv"
"$repo/build/mtk-venv/bin/python" -m pip install -r "$repo/config/mtkclient-cli-requirements.txt"
"$repo/build/mtk-venv/bin/python" "$source_dir/mtk.py" r --help >/dev/null
echo 'MTKClient CLI pronto. Il tablet non è stato toccato.'
