#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
 echo "Install FFmpeg first (brew install ffmpeg)."
 exit 1
fi
if [[ ! -x .venv/bin/frameweave ]]; then
 if command -v uv >/dev/null; then
  uv venv --python 3.12
  uv pip install .
 else
  python3 -m venv .venv
  .venv/bin/python -m pip install .
 fi
fi
if [[ ! -f "${FRAMEWEAVE_HOME:-$HOME/.cache/frameweave}/FSRCNN_x2.pb" ]]; then
 .venv/bin/frameweave setup
fi
src="${1:-}"
if [[ -z "$src" ]]; then
 src=$(osascript -e 'POSIX path of (choose file with prompt "選擇要修復的影片")')
fi
dest="$HOME/Movies/Frameweave/$(date +%Y%m%d-%H%M%S)"
.venv/bin/frameweave run "$src" "$dest"
open "$dest/compare.html"
