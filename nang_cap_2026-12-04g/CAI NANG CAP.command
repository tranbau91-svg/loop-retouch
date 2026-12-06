#!/bin/bash
# Gói 04g: MAU-02 “Kéo vùng cháy về ngưỡng” + MAU-03 nút “Tìm ảnh cháy trong dự án” (Màu sắc › Giữ chi tiết vùng cháy).
# Gốc = 04f. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="loop_retouch.py loop_retouch_ui.html"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if [ -f "$L/tran_sang.py" ] || ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in $F; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
hong=0
cp "$N/moi/tran_sang.py" "$L/tran_sang.py.tam" && mv -f "$L/tran_sang.py.tam" "$L/tran_sang.py" || hong=1
for f in $F; do [ $hong = 0 ] && { cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || hong=1; }; done
if [ $hong = 1 ]; then
  cp "$N/cu/"* "${L:?}/"; rm -f "${L:?}/tran_sang.py" "${L:?}/tran_sang.py.tam" "${L:?}/loop_retouch.py.tam" "${L:?}/loop_retouch_ui.html.tam"
  echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
echo "✅ Đã nâng cấp: Màu sắc › Giữ chi tiết vùng cháy: “Kéo vùng cháy về ngưỡng”, “Ngưỡng sáng cho phép”, nút “🔍 Tìm ảnh cháy”. Bản cũ ở: $N/cu"
