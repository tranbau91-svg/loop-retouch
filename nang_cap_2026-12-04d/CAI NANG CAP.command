#!/bin/bash
# Gói 04d: EVO-18 "Từ thư mục ảnh đã xuất" thành một lựa chọn trong Cách học, ẩn phần lái Evoto. Gốc = 04c. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"; cp -p "$L/loop_retouch_ui.html" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }
cp "$N/moi/loop_retouch_ui.html" "$L/loop_retouch_ui.html.tam" && mv -f "$L/loop_retouch_ui.html.tam" "$L/loop_retouch_ui.html" || { cp "$N/cu/"* "$L/"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }
echo "✅ Đã nâng cấp: Học từ Evoto → chọn “📁 Từ thư mục ảnh Evoto đã xuất”. Bản cũ ở: $N/cu"
