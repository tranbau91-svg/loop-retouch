#!/bin/bash
# Gói 05e: MAU-06 gộp Thư viện phong cách vào bảng Màu AI bên phải (ngay sau AI tự chỉnh); bỏ biểu tượng ở cột trái,
# bỏ thẻ "Cài sẵn của tôi" (trùng bảng Cài sẵn), nguồn cập nhật mẫu thu gọn. Gốc = 05d (đã cài). Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="loop_retouch.py loop_retouch_ui.html"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in $F; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
hong=0
for f in $F; do [ $hong = 0 ] && { cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || hong=1; }; done
if [ $hong = 1 ]; then
  for f in $F; do cp "$N/cu/$f" "${L:?}/$f"; rm -f "${L:?}/$f.tam"; done
  echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
echo "✅ Đã nâng cấp: Thư viện phong cách nằm trong bảng Màu AI (phím A). Bản cũ ở: $N/cu"
