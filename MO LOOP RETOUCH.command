#!/bin/bash
# Mở Loop Retouch (cửa sổ ứng dụng riêng). Có thể bấm đúp "Loop Retouch.app" thay cho file này.
cd "$(dirname "$0")/loop_retouch"
PY="$HOME/.venvs/loop-retouch/bin/python"
[ -x "$PY" ] || { echo "Chưa cài môi trường. Bấm đúp 'CAI DAT LOOP RETOUCH.command' trước."; read -r; exit 1; }
export OPENCV_LOG_LEVEL=ERROR
"$PY" loop_retouch_app.py
