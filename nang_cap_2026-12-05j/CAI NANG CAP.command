#!/bin/bash
# Gói 05j: EVO-20 học lại / mượn màu / bỏ màu chỉ thay MÀU, giữ cắt, da, mặt, dáng, mặt nạ, nét xoá; chỉ ảnh có chỉnh MÀU tay mới cần Ghi đè.
# Gộp luôn 05i (MAU-09 phong cách học trước cắt xoay + bỏ mặt đã xoá). Gốc = 05h (đã cài). Chạy khi Loop ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
FS="loop_retouch.py lop_chinh.py lay_mau_evoto.py hoc_bo_xuat.py"
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
mkdir -p "$N/cu"
for F in $FS; do cp -p "$L/$F" "$N/cu/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
for F in $FS; do
  if ! { cp "$N/moi/$F" "$L/$F.tam" && mv -f "$L/$F.tam" "$L/$F"; }; then
    for G2 in $FS; do cp "$N/cu/$G2" "${L:?}/$G2"; rm -f "${L:?}/$G2.tam"; done
    echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; fi
done
echo "✅ Đã nâng cấp: học lại giữ chỉnh tay + phong cách học trước cắt xoay. Bản cũ ở: $N/cu"
