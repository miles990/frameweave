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
choice="${3:-}"
set --
if [[ "$mode" == "AI 放大 2×" ]]; then
 if [[ -z "$choice" ]]; then
  choice=$(osascript -e 'set pick to choose from list {"自訂本機模型", "規則規劃", "llm 主機指令"} with prompt "選擇畫質規劃器，放大使用 FSRCNN" default items {"自訂本機模型"}' -e 'if pick is false then error number -128' -e 'return item 1 of pick')
 fi
 case "$choice" in
  "自訂本機模型")
   model=$(osascript -e 'text returned of (display dialog "本機服務的模型名稱" default answer "gpt-astra-6.3")')
   port=$(osascript -e 'text returned of (display dialog "127.0.0.1 的 API 連接埠" default answer "8800")')
   set -- --planner "$port" --model "$model" ;;
  "llm 主機指令") set -- --planner llm ;;
  "規則規劃") ;;
  *) exit 1 ;;
 esac
if [[ ! -f "${FRAMEWEAVE_HOME:-$HOME/.cache/frameweave}/FSRCNN_x2.pb" ]]; then
 .venv/bin/frameweave setup
fi
else
 set -- --no-ai
fi
dest="$HOME/Movies/Frameweave/$(date +%Y%m%d-%H%M%S)"
.venv/bin/frameweave run "$src" "$dest" "$@"
open "$dest/compare.html"
