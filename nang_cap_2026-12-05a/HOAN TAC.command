#!/bin/bash
# Trả lại bản 04o. Dự án đã tạo bằng kéo thả vẫn giữ (xoá trong danh sách dự án nếu không cần – ảnh gốc không bị đụng).
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then echo "⛔ Thoát Loop Retouch trước."; exit 1; fi
[ -f "$N/cu/loop_retouch_app.py" ] || { echo "⛔ Chưa cài nâng cấp."; exit 1; }
cp "$N/cu/"* "${L:?}/" && echo "✅ Đã trả lại bản cũ."
