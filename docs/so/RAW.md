# Giải mã RAW, nắn ống kính, bảng màu nền Evoto
- neo: `loop_retouch/loi_chinh_anh.py:giai_ma_raw_mac,doc_anh_bytes,phai_nan,ONG_EVOTO_KHONG_NAN`
- neo: `loop_retouch/mau_raw`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## RAW-02 · 03/12/2026 · [GÓI, CHƯA CÀI] Giải mã hỏng thì thử lại, không lặng lẽ dùng JPEG để học / xuất
- Vì sao: sai màu âm thầm
- Ở đâu: RAW_DU_PHONG
- Đã thử / lưu ý: kiểm thử 52/52

## RAW-01 · 03/12/2026 · Nắn theo từng ống kính; LUMIX S 18-40 Evoto không nắn
- Vì sao: lệch hình 10–13 % (GH7 + Leica 15)
- Ở đâu: phai_nan, do_meo_rw2; chan_dung_hoc.can_ong_kinh
- Đã thử / lưu ý: thêm ống mới: đếm điểm SIFT khớp trước khi thêm ngoại lệ
