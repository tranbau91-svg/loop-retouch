#!/bin/bash
# Bấm đúp để mở Loop Retouch (phần mềm chỉnh ảnh độc lập, giao diện kiểu Evoto). Đóng cửa sổ Terminal để tắt.
cd "$(dirname "$0")/loop_retouch"
PY="$HOME/.venvs/loop-retouch/bin/python"
[ -x "$PY" ] || { echo "Chưa cài môi trường. Bấm đúp 'CAI DAT LOOP RETOUCH.command' trước."; read -r; exit 1; }
export OPENCV_LOG_LEVEL=ERROR
"$PY" loop_retouch.py
