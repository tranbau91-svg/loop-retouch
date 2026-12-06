# Mặt nạ: mặt 19 vùng, người, nền, Apple Vision
- neo: `loop_retouch/mat_na_ai.py:_vision_tien_canh,phan_vung_mat_chi_tiet`
- neo: `loop_retouch/lop_chinh.py:mat_na_anh`
- neo: `loop_retouch/vision_mat.py`
- neo: `loop_retouch/dang_nguoi_ai.py`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## MNA-03 · 05/12/2026 11:02 · Phong cách học nhớ mặt nạ theo ảnh gốc + cỡ ảnh ra + băm toàn bộ thông số dựng (gói 05h); đính chính NHD-01: mặt nạ một mặt đã có tách từng người bằng Vision (ma.nguoi) nên không làm sửa tách riêng
- Vì sao: phong cách chạy sau cắt xoay nắn hình mà nhớ theo ảnh gốc nên đổi khung là mặt nạ da lệch
- Ở đâu: loop_retouch.py: ap_phong_cach (tham số them), chinh_mo_rong
- Đã thử: Hồ sơ phong cách tạm (LOOP_STYLE_HOME tạm, 6 ảnh render): khoá cũ đổi xoay 0 sang 8 lệch 13,76% px, max 85; khoá mới lệch 0, dựng lại cùng thông số vẫn dùng nhớ. Giá: tính lại mặt nạ 0,31 s thay 0,15 s mỗi khi đổi thanh trượt. Bộ kiểm thử 52/52
- Chưa xong: chưa thử với hồ sơ phong cách thật trong app

## MNA-02 · 03/12/2026 · Vá rò bộ nhớ Vision / Trợ năng
- Vì sao: Loop phình 14 GB / máy 16 GB
- Ở đâu: mac_bo_nho.py; co_ho ở mat_na_ai, ax_evoto, lay_mau_evoto…
- Đã thử / lưu ý: 45 vòng không tăng. Khai báo pyobjc phải ĐỦ tham số, thiếu là hỏng lời gọi

## MNA-01 · 16/11/2026 · Mặt nạ chi tiết 19 lớp, thẻ Phông nền
- Vì sao: (git 4097d30)
- Ở đâu: mat_na_ai.py
- Đã thử / lưu ý: xem git
