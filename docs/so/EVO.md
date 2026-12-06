# Học từ Evoto: lái Evoto, chụp, ghép ảnh, cổng kiểm, mượn màu
- neo: `loop_retouch/lay_mau_evoto.py:_DuongDi,_ghep,kiem_tra_truoc,hoc_tron_bo,muon_mau,_tho_hoc`
- neo: `loop_retouch/ax_evoto.py:cay`
- neo: `loop_retouch/loop_retouch.py:xu_ly_evoto`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## EVO-20 · 05/12/2026 11:45 · Học lại, mượn màu, bỏ màu Evoto chỉ thay MÀU, giữ chỉnh tay ngoài màu; chỉ ảnh có chỉnh MÀU tay mới bị bỏ qua (gói 05j, gộp 05i)
- Vì sao: trước đây phiên bị ghi lại bằng mặc định + màu học nên Ghi đè làm mất cắt, da, mặt nạ, nét xoá; không Ghi đè thì ảnh chỉ cắt cũng bị bỏ qua, không nhận màu mới
- Ở đâu: lay_mau_evoto.py: la_khoa_mau_hoc, chinh_tay_ngoai_mau, co_chinh_mau_tay, gop_mau_moi, hoc_va_ap, _hoc_va_ap_tam, _hoc_tron_bo, muon_mau, xoa_mau; hoc_bo_xuat.py: ap con lai
- Đã thử: Khoá màu = khoá màu của lõi trừ ev_, dm_, cd_, da_moi, gfp, giu_khoi_mat, phong cách; cộng lut, hoc_, da_hoc, da_keo, da_cong, ghi chú học. Chỉnh tay so với tệp học trước (nếu có màu Evoto) hoặc mặc định, tính TRƯỚC khi tệp học cùng tên bị thay. Thử thư mục màu tạm (st/CAI SAN là liên kết tới thư mục THẬT, đã trỏ sang tạm, kiểm không ghi gì vào thật): DSC05021 học lại không Ghi đè giữ cắt, xoay, min_da, thon_mat, mặt nạ, nét xoá, màu mới lệch Evoto 1,33; ảnh không chỉnh thì giữ rỗng nên giống hệt cách cũ; bỏ màu giữ chỉnh tay, phơi sáng về mặc định; mượn màu cho DSC05022 đã cắt giữ cắt và da, ảnh có phơi sáng tay thì bỏ qua. 2905 tệp học thật: học không bao giờ đặt khoá cắt / mặt nạ / xoá. Bộ kiểm thử 52/52
- Chưa xong: chưa thử trong app thật và lượt học Evoto thật; đường học lại chân dung (1571) và kiểm khi học lại hỏng (2804) vẫn dùng da_chinh_tay cũ; chỉnh màu tay trên ảnh có màu Evoto vẫn cần Ghi đè và Ghi đè sẽ bỏ chỉnh màu tay đó

## EVO-19 · 04/12/2026 13:00 · [EVO-19] nút ⇄ Áp cho ảnh còn lại (chế độ 📁 thư mục): ảnh không có file xuất mượn bảng màu + Da mới (không bóp dáng, không bản đồ vùng) của ảnh đã học thật giống nhất CẢ dự án; điểm = khác ảnh nhỏ + khác hướng 5 + 0,01×khoảng cách + phạt môi trường (flash 6, ISO 1,5×
- Vì sao: log2
- Ở đâu: tối đa 6, khác máy 3); dưới 15 % giống để trống + liệt kê; ảnh đã chỉnh tay giữ
- Đã thử: người dùng: học 24 ảnh từ thư mục xong nhưng 599 ảnh khác chưa có màu; ⇄ cũ chỉ tìm ±60 ảnh, phạt xa 0,4/ảnh
- Chưa xong: lay_mau_evoto.py: muon_mau (ung_vien, them_diem, dv – không truyền thì như cũ); hoc_bo_xuat.py: chia_con_lai, xem_con_lai, ap_con_lai, phat_moi_truong; loop_retouch.py xem_con_lai / ap_con_lai; ui evApConLai, tải lại dải ảnh khi xong

## EVO-18 · 04/12/2026 12:26 · [EVO-18] học từ thư mục thành lựa chọn thứ 5 trong Cách học (radio); chọn nó thì ẩn hướng dẫn / bước / quyền / số ảnh / nút ▶ Học từ Evoto / ô Chờ da, chỉ còn nút Chọn thư mục bộ xuất; bỏ khung riêng cũ
- Vì sao: người dùng: các ô tích kiểu lái Evoto không bỏ được khi muốn học từ folder (radio luôn phải chọn một)
- Ở đâu: loop_retouch_ui.html: evCach (nhận thu_muc), veCachEv, veLayEvoto
- Đã thử: đã thử: máy chủ thử cổng 8799: chọn thư mục -> chỉ còn nút thư mục; đổi lại 3 lần chụp -> hiện đủ phần lái Evoto; đổi lại thư mục đúng; nhớ lựa chọn sau tải lại; JS hợp lệ; 52/52; cài / hoàn tác trên bản giả. Lần kiểm đầu đọc textContent dính mã JS -> sai, đã đọc innerText của khung
- Chưa xong: chưa xong: gói 04d chưa cài; chưa bấm trong app thật; Tiếp tục lượt cũ khi đang chọn thư mục gửi cach=thu_muc – máy chủ bỏ qua, dùng cách đã lưu (chưa thử)

## EVO-17 · 04/12/2026 12:05 · [EVO-17] học từ ảnh Evoto đã xuất: thư mục bộ A_mau (chỉ màu) / B_da (màu + da, dáng 0) / C_full (đầy đủ), không lái Evoto; gắn nhãn môi trường mỗi ảnh vào CAI SAN/_hoc_anh/bo_xuat/<bộ>.json
- Vì sao: người dùng thấy chụp màn hình chậm (~46 s/ảnh), dễ hỏng; muốn xuất bộ theo giai đoạn / cỡ / môi trường cho Loop học
- Ở đâu: hoc_bo_xuat.py (mới): quet, tim, doc_xuat (16 bit, P3 -> sRGB, thu 2600), moi_truong, bat_dau, _chay -> lme.hoc_tron_bo(C, goc, A, B); loop_retouch.py: xu_ly_evoto xem_bo / nhap_bo; ui: evNhapBo + khung trong Học từ Evoto
- Đã thử: đã thử: 27/27 hàm nhỏ (tên thư mục, DSC0635 không ăn DSC06351, -Edit, (2), TIFF 16 bit, P3); RAW thật 3 ảnh PHUC 2 với C = khung Evoto thật đã lưu: 3/3 áp, lệch 1,56–1,81, bóp 0,68 / 17,62 / 17,12 (lượt lái Evoto 0,59 / 18,03 / 17,21), ~16–20 s/ảnh; A=B=C chạy đúng đường; file hỏng -> lỗi 1 ảnh, lượt chạy tiếp; Dừng giữa lượt; chạy chồng bị chặn; 52/52; nút hiện trên máy chủ thử. HỎNG lúc đầu: ISO đọc trống vì Quartz trả NSArray (đã sửa)
- Chưa xong: chưa xong: chưa có A / B thật từ Evoto nên chưa đo da tách khỏi dáng thật; chưa bấm trong app thật; chưa làm bước chọn bộ theo môi trường cho dự án khác; gói 04c CHƯA CÀI

## EVO-16 · 04/12/2026 11:20 · [EVO-16] cách học 3 lần chụp (màu / da thanh bóp hình về 0 / trả lại chụp bóp) theo quy trình người dùng; dải ảnh Loop theo tên hoặc giờ chụp, bắt đầu từ ảnh 1
- Vì sao: người dùng viết lại quy trình; tách da khỏi bóp hình
- Ở đâu: evoto_bop.py (mới): chup_so, ve_khong, tra_lai (ghi sổ trước, đối chiếu sau); lay_mau_evoto.py: _chup_ba_lan, _cho_da_3, _tra_lai_lan_truoc, _mo_bang_mau; chan_dung_hoc.hoc(B_da); evoto_lop ma; loop_retouch /gio_chup, ds_i; ui xepFilm
- Đã thử: Evoto thật chỉ đọc: thanh trượt cho đặt AXValue, có Hoàn tác trong menu (không dùng); Evoto giả: về 0 / trả đúng cả cặp Trái-Phải nối, mục thu gọn; Evoto không nhận -> trả lại ngay; trả hỏng -> dừng, giữ sổ; mô phỏng lượt: 30/30 ~9 s/ảnh, bấm Dừng lúc thanh ở 0 vẫn trả; da 120 s: 10/12, 2 ảnh để lỗi; B_da trên ảnh tổng hợp sai 0,283 so 0,291 (gần như nhau); 52/52. HỎNG lúc đầu: chưa có da thì khung None ngắt lượt (đã sửa)
- Chưa xong: chưa chạy Evoto thật: đặt AXValue có làm Evoto chỉnh thật không, nhóm người, thứ tự mục; thời gian thật

## EVO-15 · 04/12/2026 10:41 · [EVO-15] bỏ kiểm lệch hai khung E/R; so các kiểu học da
- Vì sao: 03z chạy thật: 2/5 học (354 bóp 18,79 px, da sau màu 18 s; 347), 3/5 bị loại nhầm vì lệch khung
- Ở đâu: lay_mau_evoto.py: _chay
- Đã thử: 14 ảnh PHUC, 24 mặt, khung chụp sau dấu da, so Evoto: ΔE da chỉ màu 3,36; bản đồ 2,01; Da mới 2,59; bản đồ + Da mới 2,04; mức 70/130 không khác; THẤT BẠI: dò thanh da (hoc_da_anh) 2,86, vân còn x0,79 (bệt; 8 mặt). Giữ bản đồ + Da mới
- Chưa xong: chưa chạy E → R thật với bản này; DSC06358 chưa học

## EVO-14 · 04/12/2026 10:05 · [EVO-14] E → R: bấm chuột thật vào biểu tượng bảng, chờ thanh điều chỉnh hiện thật; luôn chờ da; hai khung E/R khác cỡ không bị loại
- Vì sao: R chưa bao giờ mở: ô Trợ năng Chân dung báo 1 khi màn hình chỉ có E nên _mo_bang bỏ qua, _giu_mat trả 0 vẫn coi là xong; lượt 09:51 và 09:57 (cho_da=false) 5 ảnh không có da; DSC06354 có da 09:54:37 quanh lúc người dùng mở bảng Chân dung. Người dùng chỉ: bấm phím khác bấm chuột
- Ở đâu: lay_mau_evoto.py: _mo_bang,_giu_mat,_khung_doi_cot,cho_lop_da,_chay; ax_evoto.py: bang_hien,tam_o_bang
- Đã thử: nhận bảng đúng trên Evoto thật (chỉ đọc); mô phỏng chuột hỏng 0/1/9 lần; E/R cùng ảnh khớp 1400 điểm (do_lech_khung cũ ra 146 px = loại nhầm), ảnh khác / xoay bị loại; 52/52. THẤT BẠI: tin AXValue của ô bảng; phím E/R; nhận bằng con mắt mà không kiểm bảng hiện
- Chưa xong: chưa bấm chuột thật trên Evoto; chưa chứng minh mở bảng là đủ để dựng da

## EVO-13 · 04/12/2026 09:53 · [EVO-13] dấu da phải mới hơn lần dựng màu; bỏ miễn presetId -1; mặc định cách E → R
- Vì sao: 5 ảnh thử 09:46 đều chụp khi da chưa hiện mà EVO-09 vẫn cho qua (dấu cũ trùng mã, DSC06347 presetId -1 được miễn)
- Ở đâu: evoto_lop.py: trang; ui evCach
- Đã thử: vân da khung Evoto không mượt hơn bản chỉ màu (347: 6,45/6,44; 351: 4,38/5,04); DSC06350 bóp hình 0,45 so 17,64 khi dấu mới
- Chưa xong: chưa chạy E → R thật; lựa chọn cách không nhớ qua lần mở (cổng đổi mỗi lần)

## EVO-12 · 04/12/2026 09:41 · [EVO-12] cách học E → R: Chỉnh màu AI chụp màu, Chân dung giữ con mắt chụp da; kiểm lệch hai khung
- Vì sao: người dùng chỉ cách
- Ở đâu: lay_mau_evoto.py: _chup_mau_er,_giu_mat,do_lech_khung,_hoc_tron_bo(vung_mau),BOP_TOI_DA; ax_evoto.py: mat_cua_muc; ui
- Đã thử: lệch khung↔RAW 0,14–0,23 px, nền 0,0 (8 ảnh); đo lệch: da đổi 0,0, dịch 6 px ~3,3, phóng 1% ~14,5; hai khung cùng ảnh = một khung; mô phỏng; 52/52. Bóp hình 1136 ảnh: p50 1,2 p99 29 -> 17,64 của DSC06350 có thể là chỉnh toàn thân thật
- Chưa xong: chưa dùng chuột thật trên Evoto; ngưỡng 45 chỉ chặn 8/1136

## EVO-11 · 04/12/2026 09:02 · [EVO-11] bấm thẳng ô dải ảnh + đổi bảng bằng AXPress để giục Evoto
- Vì sao: Evoto bị Loop/Claude che nuốt phím, ngừng dựng da (kẹt 4/625 từ 08:56)
- Ở đâu: ax_evoto.py: bam_o_dai, bang_dang_mo, _tim_phan_tu (tên ở AXDescription, trước luôn hụt); lay_mau_evoto.py: _di_o, lay_day, cho_lop_da, sang_anh_ke, toi_ten, _cho_hoi
- Đã thử: AX trên Evoto thật có chặn bấm: đúng ô, đúng bảng; mô phỏng phím chết; 52/52
- Chưa xong: CHƯA bấm Evoto thật; không chỉnh thông số nhẹ (đổi dữ liệu chỉnh); DSC06350 bóp hình p95 17,64 bất thường chưa tìm nguyên nhân

## EVO-10 · 04/12/2026 08:46 · [EVO-10] da chậm không dừng lượt: ảnh xong da làm trước, giục Evoto, 4 vòng 12/25/40/60 s, cuối cùng học màu + liệt kê
- Vì sao: người dùng: báo nhưng vẫn làm, không đứng chờ
- Ở đâu: lay_mau_evoto.py: _UuTienDa, _danh_thuc, _chay
- Đã thử: mô phỏng 10 ca; hỏng: chờ 8 s + vội sau 8 ảnh hụt + giục sớm làm ảnh 12 s không bao giờ xong -> bỏ; 52/52
- Chưa xong: chưa thử Evoto thật

## EVO-09 · 04/12/2026 08:39 · [EVO-09] chờ lớp chân dung/da Evoto theo sổ (không nhìn hình); nút học lại chân dung giữ màu
- Vì sao: ô sáng + 2048 vàng chỉ báo màu xong: PHUC 2 177/181 khung chụp trước khi da xong
- Ở đâu: evoto_lop.py: trang; lay_mau_evoto.py: cho_lop_da, _khung_du_da, _chua_kiem_da, hoc_lai_chan_dung, _chay; loop_retouch.py; ui evHocLaiCd, evChoDa
- Đã thử: dấu c_p_f_e trùng processUuid: 158/158, 463/463, 472/472, 726/734 có dấu; mô phỏng 7 ca; hoc_lai_chan_dung 4 ảnh thật 2-5 s, LUT nguyên; 52/52; đo vân da bằng hình KHÔNG phân biệt được (bỏ); nhật ký Evoto mã hoá, thanh trượt AX chỉ là cài đặt (bỏ)
- Chưa xong: chưa thử lái Evoto thật; chưa chắc 37 ảnh có dấu từ trước khi chụp đã hiện da lúc chụp

## EVO-08 · 04/12/2026 05:01 · học Evoto không tự dừng khi Evoto ì: chờ tối đa 60 phút rồi chạy tiếp, ảnh hụt thử lại; màn hình không tắt khi Loop mở (gói 03s)
- Vì sao: 03/12 sau DSC05239, 5 ảnh liền (05240–05249) bấm phím không đổi -> _kiem_an_toan dừng lượt ở 72/464; máy KHÔNG ngủ, Loop không sập (pmset log). Vì sao Evoto ì: chưa chứng minh, nghi thiếu bộ nhớ (22:48 Loop 9,6 GB + Evoto 5,3 GB)
- Ở đâu: lay_mau_evoto.py: _cho_hoi, _evoto_tinh, _chay, _lai_lai_duoc; hang_xuat.py: mot; loop_retouch_app.py: giu_may_thuc
- Đã thử: mô phỏng Evoto 8 kiểu: bản cũ dừng sau 4 phút, bản mới ì 5 / 40 phút / 3×10 phút đủ 40/40, treo hẳn dừng sau 60 phút, Evoto thoát báo ngay; nuốt 60% phím 39/40 (cũ 11/40); 52/52
- Chưa xong: chưa lái Evoto thật; gập nắp vẫn ngủ; chưa giảm bộ nhớ

## EVO-07 · 03/12/2026 19:26 · Hết vệt bệch răng cưa dưới má / hàm (P1076421) khi áp mẫu học từ Evoto
- Vì sao: bảng màu học bị gãy ở tông da: L vào 163→143 ra 176→183→177 rồi rơi thẳng xuống 146; tắt chân dung, da mới, bản đồ vùng vẫn còn vệt, ảnh Evoto thì mịn
- Ở đâu: lut_min.py (mới): o_gay, bang_min, _trai, _chot, ap; loi_chinh_anh.py: chỗ áp lut, thanh lut_min (mặc định 100, 0 = như cũ)
- Đã thử: 19 ảnh + cỡ đầy đủ 5776: dE mặt so Evoto P1076421 7.15→7.12, không ảnh nào xấu hơn; +1,5 s mỗi ảnh có da gãy; 52/52, 9 mã ảnh không chỉnh như cũ. Cách hỏng: không có chốt _chot thì P1076787 lộ dải cạnh, P1076300 tóc sạn; chốt lấy min 2 cỡ thì mất luôn phần sửa; thay hẳn bảng mịn thì mất khối
- Chưa xong: gói 03l chưa cài; chưa thử app thật, chưa thử học ảnh mới

## EVO-06 · 03/12/2026 16:42 · chạy tiếp tưởng treo ở 'chụp 1/93': Evoto xếp theo giờ -> nhảy thẳng theo giờ chụp EXIF, báo tiến độ khi dò
- Vì sao: Loop dò từng ảnh (~0,6 s/ảnh, mấy trăm ảnh) mà không báo gì
- Ở đâu: lay_mau_evoto.py: _DuongDi._theo_gio, thu_tu_gio, gio_chup
- Đã thử: Evoto thật: thứ tự = giờ EXIF (theo dõi 100 ảnh liền đúng hết); mô phỏng 8 kiểu xếp; không hợp giờ -> dò như cũ
- Chưa xong: chưa lái Evoto thật với bản này; Evoto xếp giờ NGƯỢC vẫn dò chậm; gói 03c chưa cài

## EVO-05 · 03/12/2026 16:16 · tăng tốc học 1 ảnh: ~28,3 -> 21,7 s (Loop đang chạy song song)
- Vì sao: phân tích mặt lặp 4 lần/ảnh, làm mờ lưới 3 chiều bằng vòng lặp Python, SIFT và tìm mặt lặp
- Ở đâu: loi_chinh_anh.py: _lam_mo_3d; loop_retouch.py: nho_mat, _mats_day_du, hoc_tu_mau_mo_rong; lay_mau_evoto.py: hoc_tron_bo; chan_dung_hoc.py: _diem_sift
- Đã thử: 7 ảnh P10765xx × 2 lượt: ΔE và bảng màu y hệt, ảnh dựng so Evoto ngang hoặc hơn chút; 52/52; t5, t7 đạt
- Chưa xong: chưa thử lái Evoto thật; chưa cài (nang_cap_2026-12-03b)

## EVO-04 · 03/12/2026 15:49 · Cài gói 03/12, đo trước / sau
- Vì sao: yêu cầu người dùng
- Ở đâu: nang_cap_2026-12-03
- Đã thử: học 1 ảnh (7 ảnh, máy rảnh): 22.4 -> 18.8 s, ΔE y hệt; chậm nhất: mt_hoc (bảng màu) 6.8 s, học chân dung 4 s, hoc_ban_do 3 s
- Chưa xong: tăng tốc mt_hoc

## EVO-03 · 03/12/2026 · Học vào bộ tạm; cổng 2 so ảnh dựng xong với Evoto; giữ cố định dự án; ảnh liên tiếp theo tên; mượn ±60 và từ chối khi không giống; phiên toàn mặc định không tính là đã chỉnh
- Vì sao: học lại hỏng phá màu tốt; loại oan ảnh đèn LED; mở dự án khác ghi nhầm
- Ở đâu: _hoc_va_ap_tam, so_ket_qua, _kiem_ket_qua, _co_chinh, muon_mau
- Đã thử / lưu ý: 6 ảnh thật + 52/52; CHƯA thử lái Evoto thật; chưa thử P1087020, P1087036

## EVO-02 · 03/12/2026 · Hết màu loang + kiểm điều kiện trước loạt + chặn ảnh học sai
- Vì sao: ống kính méo mạnh, viền soi gương, giao diện Evoto lọt khung, không có cổng kiểm
- Ở đâu: kiem_tra_truoc, _kiem_mau, _hoc_thu, _cat_giao_dien
- Đã thử / lưu ý: đã chạy thật, trung vị ΔE 2,1

## EVO-01 · 03/12/2026 · Hết kẹt qua lại ảnh 1–2
- Vì sao: Evoto xếp theo giờ chụp, Loop theo tên file -> lái theo TÊN (_DuongDi)
- Ở đâu: lay_mau_evoto.py
- Đã thử / lưu ý: mô phỏng 477 ảnh đạt
