# Bảng màu (.cube), học màu, cài sẵn, thích ứng
- neo: `loop_retouch/loi_chinh_anh.py:hoc_tu_mau,doc_cube,mau_sac`
- neo: `loop_retouch/hoc_thich_ung.py`
- neo: `loop_retouch/chuan_hoa_mau.py`
- neo: `loop_retouch/video_mau.py`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## MAU-09 · 05/12/2026 11:28 · Phong cách học chuyển vào bước màu (sau màu tổng thể, trước mặt nạ / da / cắt xoay / làm nét) và bỏ mặt nằm trong vùng xoá thông minh (gói 05i)
- Vì sao: phong cách đo màu trên khung đã cắt nên màu đổi theo khung; mặt đã xoá vẫn bị chỉnh da lên nền vừa lấp
- Ở đâu: lop_chinh.py: mau_sac_lop (_TL.pc chỉ áp 1 lần); loop_retouch.py: chinh_mo_rong, _bo_mat_da_xoa
- Đã thử: DSC05021 2400 px, hồ sơ tạm: không bật phong cách thì ảnh ra y hệt bản cũ (trung tính và có chỉnh); phóng 30%: bản cũ lệch ΔE 5,6 (97,5% px quá 3), bản mới 0. Xoá thợ trang điểm: tự bỏ mặt cho ảnh y hệt bỏ tay; mặt nạ một mặt trỏ mặt đã bỏ thì ẩn, mặt sau được đánh lại số (cả khi đảo thứ tự); xoá chỗ không có mặt giữ nguyên. Bộ kiểm thử 52/52
- Chưa xong: chưa thử trong app thật, chưa thử hồ sơ phong cách thật; ngưỡng 60% khung mặt chưa thử với xoá một phần mặt

## MAU-08 · 05/12/2026 11:10 · Nghiên cứu thứ tự dây chuyền (chỉ đo, không sửa code)
- Vì sao: người dùng muốn kế hoạch thứ tự tối ưu
- Ở đâu: loi_chinh_anh.py: chinh; loop_retouch.py: chinh_mo_rong, ap_phong_cach
- Đã thử: DSC06061 ISO1600 và DSC05021 ở 2400 px: khử nhiễu màu/hạt SAU màu tốt hơn TRƯỚC màu (nhiễu a,b 1,48 so 2,97; trước màu thì màu kéo nhiễu lên lại) nên giữ thứ tự; HDR trước hay sau màu chỉ khác ΔE 0,47-0,54 nên giữ. Phong cách học chạy sau cắt nên màu đổi theo khung: cùng vùng ảnh, áp trước cắt so sau cắt ΔE 1,08-2,61 (cắt sát mặt nhiều nhất)
- Chưa xong: đề xuất: chuyển phong cách học lên sau màu tổng thể, trước mặt nạ; bỏ mặt nằm trong vùng xoá thông minh (chưa đo); tìm mặt 2 lượt cho đường học Evoto; lâu dài: giữ số thực giữa các bước màu (chưa đo dải màu)

## MAU-07 · 05/12/2026 10:22 · Bỏ mục Công cụ màu sắc (tự động màu / cân bằng trắng / tông, áp tự động nhiều ảnh) và Đồng bộ nhiều ảnh (phối màu theo ảnh chuẩn, phối phông nền) khỏi bảng Màu AI; bảng còn AI tự chỉnh + Thư viện phong cách
- Vì sao: Người dùng muốn bảng nhẹ hơn; Công cụ màu sắc trùng bảng Màu sắc và AI tự chỉnh; Đồng bộ nhiều ảnh là chức năng riêng nhưng người dùng chọn bỏ
- Ở đâu: loop_retouch.py: _gon_cay lọc thêm 2 tiêu đề (khai báo ở dòng 103–106 giữ nguyên); ui: câu hướng dẫn Màu AI; mã veMauAI, vePhoiMau, phoiMau, /phoi_mau giữ nguyên (không còn chỗ gọi từ giao diện, apTuDong vẫn dùng ở bảng Màu sắc)
- Đã thử: Đã thử máy chủ thử: bảng Màu AI còn đúng 2 mục, 12 mẫu thư viện; bảng Màu sắc còn Cân bằng trắng Tự động và nút Tự động tông màu; không lỗi giao diện; 52/52; gói 05f
- Chưa xong: CHƯA thử trong app thật; muốn lấy lại Đồng bộ nhiều ảnh: bỏ 2 tiêu đề khỏi danh sách lọc trong _gon_cay

## MAU-06 · 05/12/2026 09:46 · Gộp Thư viện phong cách vào bảng Màu AI bên phải, đứng ngay sau AI tự chỉnh (thứ tự: AI tự chỉnh, Thư viện phong cách, Công cụ màu sắc, Đồng bộ nhiều ảnh); bỏ biểu tượng Thư viện ở cột trái; bỏ thẻ Cài sẵn của tôi (trùng bảng Cài sẵn cột trái); Nguồn cập nhật gói mẫu thu vào một dòng mở ra khi cần; giữ thẻ Đề xuất và Đã học (Đã học trùng ô chọn hồ sơ ở bảng Học màu nhưng có ảnh xem trước nên giữ)
- Vì sao: Người dùng muốn gộp Thư viện phong cách với Màu AI, bỏ phần dư, đặt bên phải
- Ở đâu: loop_retouch.py: _gon_cay (không lọc bỏ mục Thư viện nữa, xếp sau ai_tu_chinh); ui: veThuVienPC, riTV ẩn (giữ khung bangTV vì bảng Góp ý mượn bangTrai tv), câu hướng dẫn Màu AI
- Đã thử: Đã thử máy chủ thử: bảng Màu AI có 4 mục đúng thứ tự, 12 mẫu Đề xuất có ảnh xem trước, áp Trung tính sạch qua hộp Giữ chi tiết có sẵn thì thông số đổi (tương phản 8, vùng sáng -15, độ tươi 8), thẻ Đã học hiện, biểu tượng cột trái ẩn, bảng Góp ý vẫn mở; 52/52; gói 05e. Lần đầu tưởng áp mẫu bị treo: thật ra hộp Giữ chi tiết đang chờ bấm
- Chưa xong: CHƯA thử trong app thật; chuột phải trên mẫu (áp nhiều ảnh / xoá) chưa thử lại ở bảng phải

## MAU-05 · 04/12/2026 21:14 · DSC06363 “không ăn thanh”: ảnh chỉ có mặt nghiêng hẳn – Apple Vision thấy mặt (box) nhưng MediaPipe không đặt được điểm mốc (lm None) -> mọi bước cần điểm mốc tự bỏ qua; giao diện nay báo rõ (cảnh báo cam ở thẻ mặt) và làm mờ các thanh đó
- Vì sao: người dùng kéo thanh mà ảnh không đổi, Loop im lặng
- Ở đâu: loop_retouch_ui.html: oNhanDien, matNghieng, canDiem, CAN_DIEM_TAB / CAN_DIEM_K, bọc ve1
- Đã thử: Quét tự động 143 thanh trên ảnh 800 px (quet_thanh.py trong scratchpad, chinh_mo_rong + tim_mat/nhan_dien_vai/phan_vung): màu ăn đủ (phơi sáng +1 EV: mức sáng 53→76; tương phản -80: độ lệch chuẩn 62→47; bão hoà -90: 67→7,5; vùng sáng/tối, trắng, nhiệt độ đều đổi); da cũ (sáng / mịn / hồng da) có tác động như ảnh khác; CHẾT riêng ở DSC06363 (so DSC06478 7 mặt có điểm): Khuôn mặt (thon_mat, v_line, dai_cam, mat_to, thon_mui, co_mieng, ha_chan_toc, thu_tran), Mắt & Răng, Trang điểm, quang_tham, bong_mat, hh_mat, khoi_*, che_hoi, don_toc. Ở “PHUC 2 – bản 2” thêm dm_* chết vì da_moi = 0 và cd_*/lut_min/hoc_ban_do chết vì lut rỗng (đúng thiết kế). THẤT BẠI: hạ ngưỡng MediaPipe 0,1 + làm sáng vùng mặt thì có 478 điểm nhưng rơi vào cái ghế cạnh mặt (sai hoàn toàn) – không dùng; ngưỡng 0,3/0,5, vùng 2–4,5 lần, cỡ 256/480/800, lật ngang: không ra điểm. Giao diện bản sao: DSC06363 hiện cảnh báo, 9 thanh Khuôn mặt + Quầng thâm/Bọng mắt… mờ; DSC06478 không cảnh báo, 0 thanh mờ; node --check, 52/52; gói cài / cài lại bị chặn / hoàn tác thư mục giả
- Chưa xong: chưa: app thật; chưa làm được chỉnh mặt nghiêng thật (cần điểm mốc cho mặt nghiêng – thử Apple Vision landmarks 76 điểm sau); ảnh nhóm có mặt chính diện + mặt nghiêng thì không cảnh báo (coDiem đúng cho ảnh) dù mặt nghiêng vẫn không ăn; gói nang_cap_2026-12-04n CHƯA CÀI

## MAU-04 · 04/12/2026 19:45 · Tìm ảnh cháy / lệch sáng: đo sáng như máy ảnh (mặt là chính, toàn khung khi không có mặt) -> đề xuất bù Phơi sáng (EV) + kéo cháy; nút 🎞 Hiện trên dải ảnh (lọc dải ảnh, chip ✕ để bỏ); thêm thanh Nâng vùng tối + Ngưỡng tối (tay, mặc định tắt)
- Vì sao: người dùng muốn tìm cả ảnh tối, xem kết quả ngay trên timeline rồi tự chỉnh; yêu cầu đo sáng khuôn mặt quan trọng nhất
- Ở đâu: tran_sang.py: THANH_TOI, _nang, ap, do_sang, ev_can, _xep_loai, bat_dau_quet, ap_ds(phoi_sang_them); loop_retouch.py: _tran_doc_nho (thêm vision_mat.tim_mat), xu_ly_tran_sang (ds_ev); loop_retouch_ui.html: LOC_ANH, datLocAnh, veTranQuet, tqAp
- Đã thử: Đo: L* mặt = trung vị vùng má (x25–75 %, y35–80 % khung mặt) gộp theo diện tích; toàn khung = trung bình L* trọng tâm Gauss sigma 0,6; mức chuẩn = trung vị dự án (≥20 ảnh) – PHUC 2 629 ảnh: mặt 66,7 (p5 49, p95 77,6), khung 47; lệch mặt -18/+13, khung ±20; EV = log2 Y(muc)/Y(L), kẹp -1,5..+2 – sau bù mặt ra 66,3–66,7. Bản sao 8 ảnh: 2 cháy, 3 tối, 2 sáng quá; hiện dải 5 ảnh, ✕ trả 629; áp chỉ đổi phoi_sang (+EV) / tran_*; tran-only giống bản cũ 256/256; node --check, 52/52. THẤT BẠI: tự Nâng vùng tối làm ảnh đêm có flash bạc / bẹt, đo trung vị cả khung bắt nhầm ảnh mặt đúng sáng -> bỏ, giữ thanh tay
- Chưa xong: chưa: app thật, quét cả dự án trong app, xem bằng mắt kết quả EV, mặt sai (lưng / mặt giả); DSC08023 không mặt đề xuất +1,83 (theo khung); gói nang_cap_2026-12-04i CHƯA CÀI

## MAU-03 · 04/12/2026 16:08 · Nút “🔍 Tìm ảnh cháy trong dự án” (hoặc các ảnh đang chọn) -> danh sách tích để duyệt -> “Áp kéo vùng cháy cho N ảnh” (dùng mức / ngưỡng đang đặt, hỏi xác nhận)
- Vì sao: người dùng muốn Loop tự tìm ảnh cháy rồi kéo về ngưỡng, có kiểm trước khi áp hàng loạt
- Ở đâu: tran_sang.py: do_chay, bat_dau_quet, ap_ds; loop_retouch.py: _tran_doc_nho, _tran_dung, xu_ly_tran_sang, đường /tran_sang/{quet,tt,dung,ap} (tt/quet/dung không xoá ảnh đã dựng); loop_retouch_ui.html: veTranQuet, tqQuet, tqTheoDoi, tqAp
- Đã thử: đo trên RAW giải mã 1/10 (giai_ma_raw_mac 0.1) + đúng thông số, không bước mặt: 12 ảnh khớp ảnh thật 1600 px (DSC06478 3,86 % / 4,76 %); JPEG nhúng HỎNG (DSC06368 3,5 % / thật 0 %, DSC06540 3,74 / 0,16) – không dùng. Ngưỡng đưa vào danh sách: ≥254 từ 1 % hoặc ≥250 từ 4 %. Bản sao PHUC 2: 629 ảnh ~5 phút, 85 ảnh vào danh sách (có DSC06478 4,31 %); áp 3 ảnh: chỉ đổi tran_sang / tran_nguong; ảnh đang mở đổi tại chỗ; 52/52
- Chưa xong: chưa: chưa xem bằng mắt 85 ảnh (có thể có ảnh cửa sổ / đèn cháy sẵn từ RAW – kéo vẫn an toàn); chưa thử app thật; gói nang_cap_2026-12-04g

## MAU-02 · 04/12/2026 15:56 · Thêm “Kéo vùng cháy về ngưỡng” + “Ngưỡng sáng cho phép” (Màu sắc › Giữ chi tiết vùng cháy)
- Vì sao: ảnh màu mượn (DSC06478 mượn DSC06347, giống 38 %) cháy: gốc RAW 0,49 % điểm ≥254, Loop 4,82 %; mặt 20–41 % điểm ≥250. “Hạ vùng cháy” cũ (giu_sang) chạy ngay sau bước màu nên da / chân dung lại đẩy sáng: 100 chỉ còn 3,23 %, mặt 19–38 %
- Ở đâu: tran_sang.py (mới): ap – nền L* lọc giữ cạnh (guidedFilter, tính ở ~700 px), uốn tanh từ gối (ngưỡng−16) tiệm cận ngưỡng, giữ chi tiết; loop_retouch.py: chi_tiet_va_tran_sang móc sau chi_tiet_khu_nhieu (sau mọi bước, trước cắt xoay)
- Đã thử: DSC06478 2000 px: 100/ngưỡng 94 -> 1,25 % ≥254, mặt 0–26 %; 100/ngưỡng 90 -> 1,05 %, mặt 0,4–5,9 %; 0,08 s; tắt -> lệch 0; 52/52 (cần LOOP_STYLE_CODE khi chạy ở bản sao)
- Chưa xong: chưa: mặc định tắt, chưa tự bật cho ảnh mượn màu / nút áp hàng loạt; mặt sáng do bảng màu (nền mặt L 77 < gối 78) ít đổi ở ngưỡng 94 – đó là việc chuẩn hoá phơi sáng (đợt 3 kế hoạch); chưa thử app thật; gói nang_cap_2026-12-04g

## MAU-01 · 03/12/2026 · Sửa ô tối ra sáng ngược; ghi .cube an toàn; giới hạn bộ đệm 48 bảng
- Vì sao: hạt xám trong vùng đen (P1087036), RAM tăng mãi
- Ở đâu: sua_dao_sang, ghi_cube, _LUT_CACHE
- Đã thử / lưu ý: nhìn ảnh P1087036: hết hạt
