#!/bin/bash
# Gói l: EVO-07 hết vệt bệch da + (gộp 03k) CAT-03 cắt sẵn theo kiểu của bạn + tự thẳng có kiểm chứng. Gốc = 03j. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in loi_chinh_anh.py loop_retouch.py loop_retouch_ui.html; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
for f in kieu_cat.py lut_min.py loi_chinh_anh.py loop_retouch.py loop_retouch_ui.html; do
  cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || { cp "$N/cu/loi_chinh_anh.py" "$N/cu/loop_retouch.py" "$N/cu/loop_retouch_ui.html" "$L/"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }; done
echo "✅ Đã nâng cấp: hết vệt bệch da + cắt sẵn theo kiểu của bạn. Bản cũ ở: $N/cu"
