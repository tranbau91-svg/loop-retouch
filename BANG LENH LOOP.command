#!/bin/bash
# Bảng lệnh Loop Retouch: chọn việc -> chép sẵn câu lệnh và mở Claude (hoặc hiện ngay, không cần Claude).
G="$(cd "$(dirname "$0")" && pwd)"; SO="$G/docs/so/so.py"; PY=/usr/bin/python3
[ -x "$PY" ] || PY="$HOME/.venvs/loop-retouch/bin/python"
chon() { osascript - "$@" <<'A'
on run a
  set k to choose from list (items 2 thru -1 of a) with title "Loop Retouch" with prompt (item 1 of a) OK button name "Chọn" cancel button name "Thoát"
  if k is false then return ""
  return item 1 of k
end run
A
}
nhap() { osascript - "$1" <<'A' 2>/dev/null
on run a
  return text returned of (display dialog (item 1 of a) default answer "" with title "Loop Retouch" buttons {"Thoát", "Tiếp"} default button "Tiếp" cancel button "Thoát")
end run
A
}
ma() { chon "Chức năng nào?" "EVO học từ Evoto" "DAM da" "RAW giải mã, ống kính" "MAU bảng màu" "BDO bản đồ sáng tối" "CDG chân dung" "MNA mặt nạ" "XUA xuất ảnh" "PHN phiên, dự án, giao diện" "AIT AI tự chỉnh" | cut -c1-3; }
gui() { [ -n "$THU" ] && { echo "$1"; exit 0; }
  printf '%s' "$1" | LC_ALL=en_US.UTF-8 pbcopy; open -a Claude || true
  osascript -e 'display notification "Mở phiên Code ở thư mục CHINH ANH AI, bấm Cmd+V rồi Enter" with title "Đã chép câu lệnh"'; }
V="${THU:-$(chon "Bạn muốn làm gì?" "1. Làm tiếp việc dở" "2. Báo lỗi / muốn sửa" "3. Chốt việc, ghi sổ" "4. Kiểm tra phần mềm (không sửa)" "5. Xem tình trạng (không cần Claude)" "6. Lịch sử một chức năng (không cần Claude)" "7. Lưu git trên máy")}"
case "$V" in
  1*) gui "/lr" ;;
  2*) Y="${NOI:-$(nhap "Tên ảnh + đang thấy gì + muốn ra sao:")}"; [ -n "$Y" ] && gui "/lr $Y" ;;
  3*) gui "/lr xong" ;;
  4*) gui "/lr kiem" ;;
  5*) clear 2>/dev/null; "$PY" "$SO" tt; [ -z "$THU" ] && read -r -p "Bấm Enter để đóng " ;;
  6*) M="${NOI:-$(ma)}"; [ -n "$M" ] && { clear 2>/dev/null; "$PY" "$SO" "$M" 30; [ -z "$THU" ] && read -r -p "Bấm Enter để đóng "; } ;;
  7*) gui "lưu git trên máy phần code và sổ, không lưu ảnh khách" ;;
esac
