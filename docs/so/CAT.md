# Cắt & Xoay (trước 03/12 xem PHN-02)
- neo: `loop_retouch/bo_cuc.py:tinh`
- neo: `loop_retouch/loop_retouch.py:cat_xoay_mo_rong,tu_dong_cat`
- lịch sử trước 03/12/2026: `git log` + docs/*.md

## CAT-03 · 03/12/2026 18:53 · ✂️ cắt sẵn theo kiểu của bạn (thư viện + tab Cắt, khung gợi ý xanh theo kiểu) + tự thẳng chỉ khi ảnh kế xác nhận góc máy
- Vì sao: xem 35 ảnh bạn cắt: rất đều (1–2 người dọc 2:3 sát đáy người giữa, ≥3 người ngang 3:2) mà vẫn làm tay 5–90 s/tấm; góc máy sai (738 báo 2,9°, 740 −4,8°, thật 0°) bạn phải bỏ
- Ở đâu: kieu_cat.py: doan; loop_retouch.py: kieu_so_do,kieu_mau,kieu_cat,kieu_bo,goc_thang_chac; ui: KC,goiYTot
- Đã thử: bỏ từng ảnh ra đoán: dọc/ngang 20/21, trùng khung 0,94 dọc 0,92 ngang (mặc định 0,79/0,87); dự án thử 55 ảnh: 20 cắt, 10 khác cảnh để nguyên, 5 báo xem lại; bỏ tất cả giữ khung đã sửa; 52/52, 9 mã băm trùng. HỎNG: bù lệch tâm trung vị kém hơn; không chặn khác cảnh thì cắt dọc làm hỏng ảnh đời thường (ngưỡng 0,22)
- Chưa xong: ảnh chụp dọc cần ≥3 mẫu; nhóm nhạc / tiệc tương tự cỡ người vẫn bị cắt 4%; chưa thử app thật, 476 ảnh

## CAT-02 · 03/12/2026 18:06 · ảnh xoay nhỏ: lúc chỉnh khung thấy TRỌN ảnh đã xoay, khung kéo ra tới mép ảnh thật
- Vì sao: CUONG 1_P1399683 tự thẳng -2.5° nên bị phóng 6,4% kín góc, mất ~12% ảnh
- Ở đâu: loop_retouch.py: cat_xoay_mo_rong; loop_retouch_ui.html: gocCat, lotAnh, noiKhung, kepKhung, khungLon, oKhung, pointermove khungCat
- Đã thử: toạ độ khung giữ nguyên ảnh cũ, cho phép ra ngoài 0..1; 9 mã băm ảnh cũ trùng; 52/52; trình duyệt thử kéo/Enter/ảnh kế/xoay90+lật trên RW2 thật; hỏng: dung sai 3e-4 + làm tròn 4 số làm khung kẹt -> 5 số, dung sai 2 mức
- Chưa xong: chưa thử trong WKWebView; khung gợi ý/cắt hàng loạt vẫn giới hạn trong 0..1

## CAT-01 · 03/12/2026 17:54 · Enter cắt + xem kết quả tại chỗ (Enter lần nữa chỉnh lại); khung gợi ý xanh nét đứt tách khung chính trắng; nhớ tỉ lệ tấm trước thành khung nháp chưa ghi vào ảnh; D đảo dọc/ngang
- Vì sao: Enter nhảy tấm luôn không thấy kết quả, khung gợi ý lẫn khung chính
- Ở đâu: loop_retouch_ui.html: enterCat, xongTaiCho, datKhungNho, nhanKhungNho, nhoTiLe, daoKhung, veGoiY (thay hành vi Enter của PHN-02; CN.ke2 mặc định tắt)
- Đã thử: TT 26.11: cả chuỗi Enter, mũi tên, D, Enter, quay lại đúng; gợi ý 73–100%; mở xem ảnh không ghi gì
- Chưa xong: chưa thử app thật

