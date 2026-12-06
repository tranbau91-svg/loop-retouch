#!/bin/bash
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"
FS="loop_retouch.py tro_ly.py loop_retouch_ui.html gop_y_khach.py loi_chinh_anh.py"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then echo "⛔ Thoát Loop Retouch trước."; exit 1; fi
for F in $FS; do [ -f "$N/cu/$F" ] || { echo "⛔ Chưa cài nâng cấp."; exit 1; }; done
for F in $FS; do cp "$N/cu/$F" "${L:?}/" || { echo "⛔ Lỗi khi trả lại $F"; exit 1; }; done
echo "✅ Đã trả lại bản cũ."
