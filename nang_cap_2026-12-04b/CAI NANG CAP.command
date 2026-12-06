#!/bin/bash
# Gói 04b: EVO-15 + EVO-16 cách học 3 lần chụp, dải ảnh theo tên / giờ chụp. Gốc = 03z (thay 04a). Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
[ -e "$L/evoto_bop.py" ] && { echo "⛔ Đã có evoto_bop.py – dừng, chưa đổi gì."; exit 1; }
mkdir -p "$N/cu"
for f in evoto_lop.py chan_dung_hoc.py lay_mau_evoto.py loop_retouch.py loop_retouch_ui.html; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
for f in evoto_lop.py chan_dung_hoc.py lay_mau_evoto.py loop_retouch.py loop_retouch_ui.html evoto_bop.py; do
  cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || { cp "$N/cu/"* "$L/"; rm -f "$L/evoto_bop.py"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }; done
echo "✅ Đã nâng cấp: học Evoto 3 lần chụp, dải ảnh theo tên / giờ chụp. Bản cũ ở: $N/cu"
