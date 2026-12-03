---
name: lr
description: Làm việc với Loop Retouch theo sổ mã chức năng. Dùng khi người dùng gõ /lr, "lr …", "tiếp tục Loop", báo lỗi hay muốn sửa / nâng cấp Loop Retouch, hoặc sau mất điện.
argument-hint: "[trống = tiếp tục] | MÃ yêu cầu | xong | kiem | lichsu MÃ"
---
Thư mục gốc G = `/Volumes/SAMSUNG DO/3 PHAN MEM/31 ANH/CHINH ANH AI` (đổi chỗ thì tìm nơi có `docs/so/so.py`). Trả lời tiếng Việt, ngắn.
Luôn bắt đầu: `cd G && python3 docs/so/so.py tt`. Luật trong `G/CLAUDE.md` luôn áp dụng.

- **trống**: có việc dở → kiểm code xem đã làm tới đâu (đừng tin ghi chép suông), nói 3–5 dòng rồi làm tiếp phần chưa xong; không có → báo tình trạng, hỏi cần gì.
- **MÃ yêu cầu** (chưa có mã → tự chọn từ `so.py`, nói rõ mã đã chọn):
  1. `so.py MÃ` và `so.py tim "từ khoá"` – xem đã sửa thử gì, cách nào từng thất bại; chỉ mở hàm trong "neo".
  2. Tái hiện lỗi / đo TRƯỚC khi sửa; tìm nguyên nhân gốc.
  3. `so.py mo MÃ "định làm | file"`. Loop đang chạy → sửa trên bản sao, đóng gói vào `nang_cap_<ngày>/` (xem gói cũ làm mẫu). Có gói CHƯA CÀI → lấy `moi/` của gói đó làm gốc.
  4. Sửa ít nhất có thể, gắn `# [MÃ-số]`. Thử ảnh thật + bộ kiểm thử; so ảnh không chỉnh trước / sau phải như cũ.
  5. Làm bước "xong".
- **xong**: `so.py ghi MÃ "việc | vì sao | file: hàm | đã thử (kèm số đo, cả cách hỏng) | chưa xong"` → `so.py dong MÃ` → `so.py kiem`. Báo: đã sửa gì, đã thử gì, CHƯA thử gì.
- **kiem**: `so.py kiem` + bộ kiểm thử + lỗi mới trong `~/Library/Logs/LoopRetouch.log`. Chỉ báo cáo, không tự sửa.
- **lichsu MÃ**: `so.py MÃ 20`, kể lại bằng lời dễ hiểu.

Không tự commit, push, cài gói, dừng Loop hay bấm Evoto.
