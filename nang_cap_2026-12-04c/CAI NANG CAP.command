#!/bin/bash
# Gói 04c: EVO-17 học từ ảnh Evoto đã xuất (A màu / B da / C đầy đủ). Gốc = 04b. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
[ -e "$L/hoc_bo_xuat.py" ] && { echo "⛔ Đã có hoc_bo_xuat.py – dừng, chưa đổi gì."; exit 1; }
mkdir -p "$N/cu"
for f in loop_retouch.py loop_retouch_ui.html; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
for f in loop_retouch.py loop_retouch_ui.html hoc_bo_xuat.py; do
  cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || { cp "$N/cu/"* "$L/"; rm -f "$L/hoc_bo_xuat.py"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }; done
echo "✅ Đã nâng cấp: Học màu → Học từ Evoto → 📁 Học từ ảnh Evoto đã xuất. Bản cũ ở: $N/cu"
