#!/bin/bash
# Gói 04j: PHN-07 tab "Góp ý khách" – nhập yêu cầu sửa của khách theo từng ảnh (nút có sẵn A/B/C + mức + lời khách),
# áp thành thông số có giới hạn, lọc dải ảnh, nhập tệp JSON từ trang khách. Gốc = 04i (đã cài). Chạy khi Loop ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="loop_retouch.py loop_retouch_ui.html"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
if [ -e "$L/gop_y_khach.py" ]; then echo "⛔ Đã có gop_y_khach.py (đã cài rồi?) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in $F; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
hong=0
for f in $F gop_y_khach.py; do [ $hong = 0 ] && { cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || hong=1; }; done
if [ $hong = 1 ]; then
  cp "$N/cu/"* "${L:?}/"; rm -f "${L:?}/gop_y_khach.py" "${L:?}/gop_y_khach.py.tam" "${L:?}/loop_retouch.py.tam" "${L:?}/loop_retouch_ui.html.tam"
  echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
echo "✅ Đã nâng cấp: tab “Góp ý khách” ở cột phải. Bản cũ ở: $N/cu"
