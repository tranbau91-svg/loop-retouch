# Xuất ảnh, EXIF, chạy song song
- neo: `loop_retouch/loop_retouch.py:xuat_mot,xuat_bo,xuat_theo_cs,exif_xuat`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## XUA-02 · 03/12/2026 · [GÓI, CHƯA CÀI] Thiếu dữ liệu thì báo, không xuất sai; giữ cố định dự án
- Vì sao: xuất ra ảnh không màu, không báo
- Ở đâu: thieu_du_lieu, xuat_mot, xuat_bo
- Đã thử / lưu ý: t7: đổi dự án giữa chừng đạt

## XUA-01 · 01/12/2026 · Giữ EXIF, xuất song song 3 luồng, Huỷ + thời gian còn lại
- Vì sao: mất EXIF, chậm
- Ở đâu: xuat_bo, exif_xuat
- Đã thử / lưu ý: giống từng điểm ảnh bản tuần tự
