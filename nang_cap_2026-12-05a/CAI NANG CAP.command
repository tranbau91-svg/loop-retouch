#!/bin/bash
# Gói 05a: PHN-12 kéo thư mục thả vào cửa sổ Loop = luôn tạo DỰ ÁN MỚI (trùng tên tự thêm (2), (3)…); nút ＋ trên cùng
# không còn thêm vào dự án đang mở. XUA-11 hộp Hàng chờ xuất nhận thư mục kéo vào / nút "📁 Thêm thư mục…".
# Gốc = 04o (đã cài). Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="loop_retouch.py loop_retouch_ui.html loop_retouch_app.py"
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
echo "✅ Đã nâng cấp: kéo thư mục vào = dự án mới (tự đổi tên trùng); kéo vào Hàng chờ xuất. Bản cũ ở: $N/cu"
