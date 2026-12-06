#!/bin/bash
# Gói 04e: EVO-19 áp màu đã học (từ thư mục) cho các ảnh còn lại – mượn từ ảnh giống nhất cả dự án. Gốc = 04d. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="lay_mau_evoto.py hoc_bo_xuat.py loop_retouch.py loop_retouch_ui.html"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in $F; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
for f in $F; do
  cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || { cp "$N/cu/"* "$L/"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }; done
echo "✅ Đã nâng cấp: Học từ Evoto → 📁 Từ thư mục → nút “⇄ Áp cho ảnh còn lại”. Bản cũ ở: $N/cu"
