#!/bin/bash
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then echo "⛔ Thoát Loop Retouch trước."; exit 1; fi
[ -f "$N/cu/lay_mau_evoto.py" ] || { echo "⛔ Chưa cài nâng cấp."; exit 1; }
cp "$N/cu/"* "$L/" && rm -f "$L/evoto_bop.py" && echo "✅ Đã trả lại bản cũ."
