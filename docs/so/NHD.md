# Nhận diện người, vai
- neo: `loop_retouch/nhan_nguoi.py:nhan_dien`
- neo: `loop_retouch/loi_chinh_anh.py:nhan_dien_vai`
- lịch sử trước 03/12/2026: `git log` + docs/*.md

## NHD-02 · 05/12/2026 11:02 · Tìm mặt lượt 2 bằng Apple Vision ở 4000 px, chỉ thêm mặt mới vào cuối (gói 05h)
- Vì sao: DSC05021 lượt 2900 sót thợ trang điểm mặt nghiêng đeo khẩu trang nên không chọn được người đó và mặt nạ một mặt dính tạp dề
- Ở đâu: loop_retouch.py: _them_mat_luot_2, phan_tich, CANH_DAI_TIM_MAT_2
- Đã thử: 31 ảnh PHUC 1: thêm 8 mặt trên 7 ảnh, 6 mặt thật, 1 đầu cúi (khung ở tai), 1 NHẦM bàn tay giơ ngón cái DSC06061; thứ tự mặt cũ giữ nguyên cả 31 ảnh; chậm thêm 0,24 s mỗi ảnh (39,1 lên 46,5 s). Không chỉnh: ảnh ra y hệt. Chỉnh da: chỉ khác ở mặt thợ (0,08% px), bàn tay nhầm 0 px đổi. Cách lọc THẤT BẠI: độ tin cậy Vision (tay 0,53 cao hơn mặt thật), kiểm lại bằng điểm mặt Vision trên ảnh cắt phóng to (loại tay nhưng loại luôn 5 mặt thật). Mặt mới gắn luot2 True, lm None. Bộ kiểm thử 52/52
- Chưa xong: chưa thử trong app thật; chưa có cách lọc tay nhầm; đường hoc Evoto (dòng 1302) và lõi loi_chinh_anh 3636 vẫn tìm 1 lượt

## NHD-01 · 05/12/2026 10:47 · Nghiên cứu vị trí Nhận diện / Mặt nạ (DSC05021.ARW, chỉ đo)
- Vì sao: người dùng hỏi nên đặt 2 bước ở đâu trong dây chuyền
- Ở đâu: loop_retouch.py: phan_tich, chinh_mo_rong, ap_phong_cach; lop_chinh.py: mat_na_anh, ap_mat_na
- Đã thử: Độ sáng KHÔNG ảnh hưởng: gốc / tự chỉnh / -1.5EV / +1EV đều 1 mặt, 478 điểm, IoU mặt nạ người 0.94-0.96, lệch điểm TB 4-7px (nhiễu mô hình). Cỡ 2900 bỏ sót mặt nghiêng đeo khẩu trang (thợ trang điểm), 4000 bắt được (Vision 0.17s, phan_tich 0.65 -> 0.95s), 3600 vẫn sót; mặt thêm không có điểm mặt. Mặt nạ một mặt vẫn lấn sang người bên cạnh vì phân vùng theo khung chứ không theo từng người. Phong cách học chạy sau cắt/xoay nhưng nhớ mặt nạ theo ảnh gốc: sau cắt 40% IoU da cũ/mới 0.05 (lệch hẳn); hiện thư viện phong cách trống nên chưa gây hại
- Chưa xong: chưa sửa gì; đề xuất: tìm mặt 2 tầng (2900 + Vision 4000), khoá nhớ mặt nạ phong cách theo cả tham số hình học, tách mặt nạ từng người

