#!/bin/bash
# Cài bản nâng cấp Loop Retouch 03/12/2026. Chạy khi Loop Retouch ĐÃ THOÁT.
N="$(cd "$(dirname "$0")" && pwd)"; L="${LOOP_DICH:-$N/../loop_retouch}"; L="$(cd "$L" && pwd)" || exit 1
if [ -z "$LOOP_DICH" ] && pgrep -f "loop_retouch_app.py|loop_retouch/loop_retouch.py" >/dev/null; then
  echo "⛔ Loop Retouch đang chạy – chờ học xong, thoát Loop Retouch rồi chạy lại. Chưa đổi gì."; exit 1; fi
if ! (cd "$L" && shasum -a 256 -c "$N/goc.sha256" >/dev/null 2>&1); then
  echo "⛔ File Loop Retouch đã đổi so với lúc chuẩn bị (hoặc đã cài rồi) – dừng, chưa đổi gì."; exit 1; fi
P="$HOME/.venvs/loop-retouch/bin/python"
for f in "$N"/moi/*.py; do case "$f" in */._*) continue;; esac
  "$P" -c "import ast,sys;ast.parse(open(sys.argv[1],encoding='utf-8').read())" "$f" || { echo "⛔ $f hỏng – chưa đổi gì"; exit 1; }; done
rm -rf "$N/cu.tam"; mkdir -p "$N/cu.tam"
for f in ax_evoto bo_cuc da_moi_mh dang_nguoi_ai lay_mau_evoto loi_chinh_anh loop_retouch mac_bo_nho mat_na_ai video_mau vision_mat; do
  [ -f "$L/$f.py" ] || continue   # file mới
  cp -p "$L/$f.py" "$N/cu.tam/" || { echo "⛔ Không sao lưu được – chưa đổi gì"; exit 1; }; done
rm -rf "$N/cu"; mv "$N/cu.tam" "$N/cu"
for f in ax_evoto bo_cuc da_moi_mh dang_nguoi_ai lay_mau_evoto loi_chinh_anh loop_retouch mac_bo_nho mat_na_ai video_mau vision_mat; do
  cp "$N/moi/$f.py" "$L/$f.py.tam" && mv -f "$L/$f.py.tam" "$L/$f.py" || {
    cp "$N"/cu/*.py "$L/"; echo "⛔ Lỗi khi chép – đã trả lại bản cũ"; exit 1; }; done
echo "✅ Đã nâng cấp. Mở Loop Retouch → Học từ Evoto → Chạy tiếp / Làm lại ảnh lỗi. Bản cũ ở: $N/cu"
