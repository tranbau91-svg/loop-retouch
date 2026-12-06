#!/bin/bash
# Gói 04m: PHN-10 Nhân đôi dự án (menu chuột phải của dự án): dự án mới dùng CHUNG ảnh gốc, mang theo chỉnh sửa,
# sao, culling, góp ý; từ đó chỉnh màu khác riêng, không ảnh hưởng dự án gốc. Gốc = 04l (đã cài). Chạy khi Loop ĐÃ THOÁT.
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
  cp "$N/cu/"* "${L:?}/"; rm -f "${L:?}/loop_retouch.py.tam" "${L:?}/loop_retouch_ui.html.tam"
  echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
echo "✅ Đã nâng cấp: chuột phải vào dự án › “Nhân đôi dự án (chỉnh màu khác)…”. Bản cũ ở: $N/cu"
