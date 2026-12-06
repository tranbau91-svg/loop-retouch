# Trang điểm
- neo: `loop_retouch/trang_diem.py`
- lịch sử trước 03/12/2026: `git log` + docs/*.md

## TDM-01 · 04/12/2026 14:40 · Sửa cả bảng Trang điểm không áp trên ảnh ≥2 người (hoặc khi đã kẻ mày)
- Vì sao: biến vung (hàm phân vùng) bị ghi đè bằng mặt nạ bool -> mặt thứ 2 / bước son văng TypeError, cả bước bị bỏ, lỗi chỉ nằm trong da._LOI
- Ở đâu: trang_diem.py: ap (đổi tên biến thành chon)
- Đã thử: DSC06388 (2 mặt) 1800 px: son 100 trước 10 px đổi + lỗi, sau 1214 px đổi, tối đa 49/255; má hồng 2853 px; 52/52 kiểm thử
- Chưa xong: chưa thử trong app thật; gói nang_cap_2026-12-04f

