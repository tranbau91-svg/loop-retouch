#!/bin/bash
# Gói 05d: PHN-14 trả biểu tượng Góp ý khách về cột trái như cũ, số yêu cầu chờ sửa hiện đỏ trên biểu tượng (không có thì ẩn);
# bỏ mục Góp ý trong chuông Thông báo. Gốc = 05c (đã cài). Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="loop_retouch_ui.html"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
cp -p "$L/$F" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }
if ! { cp "$N/moi/$F" "$L/$F.tam" && mv -f "$L/$F.tam" "$L/$F"; }; then
  cp "$N/cu/$F" "${L:?}/$F"; rm -f "${L:?}/$F.tam"
  echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
echo "✅ Đã nâng cấp: Góp ý khách về cột trái, có số chờ sửa trên biểu tượng. Bản cũ ở: $N/cu"
