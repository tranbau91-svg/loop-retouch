#!/bin/bash
# Gói 06b: RAW-04 bảng màu nền "như EVOTO" (học từ Panasonic S5M2) chỉ áp cho RAW Panasonic; máy khác (Sony…) bỏ – lệch Evoto ít hơn.
# Gộp 06a (PHN-16 phản hồi khách nhiều dự án) và 05l (Trợ lý Claude đủ bộ). Gốc = 05k (đã cài). Chạy khi Loop ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
FS="loop_retouch.py tro_ly.py loop_retouch_ui.html gop_y_khach.py loi_chinh_anh.py"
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
echo "✅ Đã nâng cấp: bảng màu nền chỉ cho Panasonic + phản hồi khách nhiều dự án + Trợ lý Claude đủ bộ. Bản cũ ở: $N/cu"
echo "⚠️  Dự án máy Sony đã học màu trước đây (PHUC, PHUC 2 – bản 2) sẽ đổi màu: học lại, hoặc chọn 'RAW: như EVOTO (cũ)' trên thanh trên cùng khi mở các dự án đó."
