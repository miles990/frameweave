#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if [[ ! -x .venv/bin/frameweave ]]; then
 if command -v uv >/dev/null; then
  uv venv --python 3.12
  uv pip install .
 else
  python3 -m venv .venv
  .venv/bin/python -m pip install .
 fi
fi
src="${1:-}"
if [[ -z "$src" ]]; then
 src=$(osascript -e 'POSIX path of (choose file with prompt "選擇照片或影片")')
fi
mode="${2:-}"
if [[ -z "$mode" ]]; then
 mode=$(osascript -e 'button returned of (display dialog "選擇處理方式" buttons {"取消", "原尺寸・無 AI", "AI 放大 2×"} default button 2 cancel button 1)')
fi
set --
if [[ "$mode" == "AI 放大 2×" ]]; then
if [[ ! -f "${FRAMEWEAVE_HOME:-$HOME/.cache/frameweave}/FSRCNN_x2.pb" ]]; then
 .venv/bin/frameweave setup
fi
else
 set -- --no-ai
fi
dest="$HOME/Movies/Frameweave/$(date +%Y%m%d-%H%M%S)"
.venv/bin/frameweave run "$src" "$dest" "$@"
open "$dest/compare.html"
