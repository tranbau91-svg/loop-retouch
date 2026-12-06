#!/bin/bash
# Gói 04i: MAU-04 Tìm ảnh cháy / lệch sáng (đo sáng như máy ảnh: mặt là chính, toàn khung khi không có mặt) -> bù Phơi sáng
# theo EV đề xuất + kéo cháy; nút "Hiện trên dải ảnh" (lọc dải ảnh, ✕ để bỏ); thêm thanh Nâng vùng tối (tự kéo, mặc định tắt).
# Gốc = 04h. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="loop_retouch.py loop_retouch_ui.html tran_sang.py"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in $F; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
hong=0
for f in $F; do [ $hong = 0 ] && { cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || hong=1; }; done
if [ $hong = 1 ]; then
  cp "$N/cu/"* "${L:?}/"; rm -f "${L:?}/loop_retouch.py.tam" "${L:?}/loop_retouch_ui.html.tam" "${L:?}/tran_sang.py.tam"
  echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
echo "✅ Đã nâng cấp: Màu sắc › Giữ chi tiết vùng cháy & vùng tối › “🔍 Tìm ảnh cháy / lệch sáng”. Bản cũ ở: $N/cu"
