# Giải mã RAW, nắn ống kính, bảng màu nền Evoto
- neo: `loop_retouch/loi_chinh_anh.py:giai_ma_raw_mac,doc_anh_bytes,phai_nan,ONG_EVOTO_KHONG_NAN`
- neo: `loop_retouch/mau_raw`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## RAW-04 · 06/12/2026 10:48 · Bảng màu nền như EVOTO (evoto_s5m2.cube, học từ Panasonic S5M2) chỉ áp cho RAW Panasonic .rw2, máy khác bỏ; thêm chế độ RAW: như EVOTO (cũ) giữ cách áp cho mọi máy · vì sao: RAW-03 thấy bảng màu làm ảnh Sony lệch Evoto thêm (đỏ ngả tím, tối) · file: loi_chinh_anh.py RAW_BANG_MAU_MAY, giai_ma_raw_mac; loop_retouch.py CHE_DO_RAW, dat_che_do_raw; UI chonRAW thêm evoto_cu · đã thử: 47 ảnh so ảnh Evoto xuất (chế độ như EVOTO, không nắn): Sony A7M4 24 ảnh (EVOTO/A chỉ màu) bỏ bảng màu tốt hơn 23/24, ΔE nguyên 6,96 -> 5,41, sau khớp thanh 3,53 -> 2,94; Panasonic S5M2 23 ảnh (mau_da/evoto_30_11 + evoto_xuat) giữ bảng màu tốt hơn 15/23, 5,52 so 5,90 (có thể lẫn ảnh đã dùng để học bảng màu). Bản sao: evoto Sony = giải mã không bảng màu, Panasonic = có bảng màu, byte trùng; evoto_cu = cũ byte trùng; ảnh nhỏ dải ảnh dùng JPEG nhúng nên không đổi; pyflakes sạch phần sửa, node ok, 52/52; gói 06b cài / từ chối lần 2 / hoàn tác trên thư mục giả OK · chưa xong: dự án PHUC (464 ảnh) và PHUC 2 – bản 2 (629) đã học màu trên nền có bảng màu sẽ đổi màu: học lại hoặc chọn như EVOTO (cũ); chưa đo GH7 / Canon / Nikon (GH7 là .rw2 nên vẫn có bảng màu); chưa thử app thật; chế độ chọn là chung toàn Loop, chưa nhớ theo từng dự án; gói 06b gộp 06a và 05l

## RAW-03 · 06/12/2026 10:40 · Thử 3 ảnh Sony ILCE-7M4 (PHUC 2: DSC06352 flash, DSC06405, DSC06512 ngoài trời) so ảnh Evoto A chỉ màu, chưa sửa code · vì sao: tìm gốc khó khớp thanh Loop với Evoto · file: scratchpad raw_thu/so.py; loi_chinh_anh.py giai_ma_raw_mac, RAW_BANG_MAU · đã thử: đo ΔE2000 trung bình / p95, bỏ viền 8%, khớp trên nửa điểm chấm nửa kia. Nguyên bản: macOS + cube evoto_s5m2 13,1 / 9,2 / 4,2; macOS không cube 10,3 / 6,0 / 3,7 → cube học từ Panasonic S5M2 làm ảnh Sony LỆCH THÊM (đỏ ngả tím, tối hơn). Sau khi khớp đường cong từng kênh (giới hạn trên của thanh): có cube 3,7 / 3,5 / 3,8; không cube 2,9 / 2,8 / 3,5; thêm ma trận 3x3 không cube 2,5 / 2,3 / 3,3. Đường mới rawpy tuyến tính + ma trận máy ProPhoto, KHÔNG có hồ sơ DCP: 3,9 / 3,7 / 3,8 → THẤT BẠI, kém macOS; ma trận máy thô thiếu bảng xoay sắc của hồ sơ Adobe. Lỗi kịch bản lần 1: công tắc cube kẹt ở ảnh 2 và 3, ma trận khớp sai thứ tự, đã sửa · chưa xong: chưa có DCP Adobe cho ILCE-7M4 (cần Adobe DNG Converter, người dùng phải đồng ý cài); chỉ 3 ảnh 1 máy 1 buổi; bỏ cube cho máy Sony sẽ làm lệch màu đã học của dự án Sony (học trên nền có cube) nên phải học lại; phần còn lệch ~2,3–3,5 sau khớp là chỉnh cục bộ / AI Look, thanh toàn ảnh không bù được

## RAW-02 · 03/12/2026 · Giải mã hỏng thì thử lại, không lặng lẽ dùng JPEG để học / xuất
- Vì sao: sai màu âm thầm
- Ở đâu: RAW_DU_PHONG
- Đã thử / lưu ý: kiểm thử 52/52

## RAW-01 · 03/12/2026 · Nắn theo từng ống kính; LUMIX S 18-40 Evoto không nắn
- Vì sao: lệch hình 10–13 % (GH7 + Leica 15)
- Ở đâu: phai_nan, do_meo_rw2; chan_dung_hoc.can_ong_kinh
- Đã thử / lưu ý: thêm ống mới: đếm điểm SIFT khớp trước khi thêm ngoại lệ
