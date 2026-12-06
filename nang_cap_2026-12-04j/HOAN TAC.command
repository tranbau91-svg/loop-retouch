#!/bin/bash
# Trả lại bản 04i. Góp ý đã nhập (du_an/<mã>/gop_y_khach.json) và thông số đã áp vào ảnh vẫn giữ.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then echo "⛔ Thoát Loop Retouch trước."; exit 1; fi
[ -f "$N/cu/loop_retouch_ui.html" ] || { echo "⛔ Chưa cài nâng cấp."; exit 1; }
cp "$N/cu/"* "${L:?}/" && rm -f "${L:?}/gop_y_khach.py" && echo "✅ Đã trả lại bản cũ."
