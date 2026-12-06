#!/bin/bash
# Gói 04f: PHN-06 bảng phải gọn (ẩn bảng Chân dung trùng, ẩn thanh trùng, thanh Da mới mạnh hơn) + TDM-01 sửa Trang điểm không áp. Gốc = 04e. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
F="trang_diem.py da_moi.py loop_retouch.py loop_retouch_ui.html"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for f in $F; do cp -p "$L/$f" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
for f in $F; do
  cp "$N/moi/$f" "$L/$f.tam" && mv -f "$L/$f.tam" "$L/$f" || { cp "$N/cu/"* "$L/"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }; done
echo "✅ Đã nâng cấp: bảng phải gọn (một thanh cho mỗi việc), thanh Da mới mạnh hơn, Trang điểm áp được. Bản cũ ở: $N/cu"
