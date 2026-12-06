# Phiên chỉnh từng ảnh, dự án, giao diện, máy chủ
- neo: `loop_retouch/loop_retouch.py:luu_phien,doc_phien,mo_anh,mo_du_an`
- neo: `loop_retouch/loop_retouch_ui.html`
- neo: `loop_retouch/loop_retouch_app.py`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## PHN-16 · 06/12/2026 09:25 · Phản hồi khách tim / chọn / khen / góp ý: nhập 1 file, đối chiếu tên ảnh ở nhiều dự án, tự gom vào dự án dòng thời gian Phản hồi khách (liên kết, chỉnh trong đó lưu về dự án gốc) · vì sao: khách chọn ảnh từ nhiều dự án (máy, buổi) cần sửa một chỗ · file: gop_y_khach.py them_phan_hoi tom_phan_hoi khoa_khach; loop_retouch.py lien_cua du_an_cua_anh tep_phien _gy_anh nhap_phan_hoi tao_dong_phan_hoi /phan_hoi/nhap /phan_hoi/gom /bo_anh; UI nút tim ở bảng Dự án, hộp hopPhh, huy hiệu dải ảnh, lọc Tim/Chọn/Khen ở bảng Góp ý · đã thử: máy chủ thử 3 dự án + bản nhân đôi: hậu tố _KHACH khớp, tên lạ báo thiếu, trùng tên khác máy báo trùng và gắn cả hai, nhập lại thêm 0 và dùng lại cùng dòng, bản nhân đôi không lặp ảnh, chỉnh trong dòng lưu vào phiên dự án gốc, xong góp ý cập nhật gốc, chặn học Evoto trong dòng, xoá dòng giữ phiên gốc, ảnh gốc sha không đổi; trình duyệt thử nhập file 8 ảnh hiện đúng huy hiệu, không lỗi console; pyflakes sạch, node check ok, 52/52; gói 06a cài / từ chối cài lại / hoàn tác trên thư mục giả OK. Lỗi kịch bản thử: dùng tên P1003 sai nên khen báo thiếu, sửa thành P103 · chưa xong: chưa thử app thật, chưa có trang khách thật, sao / culling / kiểu cắt vẫn riêng theo dòng chứ không theo gốc, nhân đôi một dòng phản hồi không mang liên kết; gói 06a gộp 05l, 05l ĐÃ THAY

## PHN-15 · 05/12/2026 10:26 · Bỏ ô thông báo nổi màu kem góc phải trên: thongBao chỉ ghi vào chuông Thông báo; chuông nháy (lắc 0,7 s) khi có tin mới; tin có ⚠ / lỗi / thất bại / bị gián đoạn ghi loại cảnh báo, số trên chuông đỏ; bỏ dấu ⚠ đầu câu để không hiện hai lần
- Vì sao: Người dùng thấy vẫn còn thông báo nằm ngoài chuông (ví dụ Lấy mẫu Evoto bị gián đoạn)
- Ở đâu: ui: thongBao, #thongBao ẩn, @keyframes tbNhay, tbThem tính canh vào TB.loi
- Đã thử: Đã thử máy chủ thử: tin thường số 1 xanh + chuông nháy, tin cảnh báo số 2 đỏ, ô nổi display none, trong chuông có đủ 2 tin, một dấu ⚠; chỉ còn .thongBao là ô nổi (menu, hộp thoại, lớp kéo thả là giao diện bình thường); 52/52; gói 05g
- Chưa xong: CHƯA thử app thật; alert() hộp lỗi gốc của macOS vẫn hiện như cũ (có ghi vào chuông); tin Lấy mẫu Evoto bị gián đoạn còn 1 ảnh là lượt học cũ 04/12 chưa xong – vẫn báo mỗi lần mở cho tới khi chạy tiếp hoặc bỏ lượt đó

## PHN-14 · 05/12/2026 09:32 · Trả biểu tượng Góp ý khách về cột trái như trước PHN-13, bỏ mục Góp ý trong chuông và số góp ý trên chuông; số yêu cầu chờ sửa của dự án đang mở hiện đỏ trên biểu tượng, không có thì ẩn; tooltip ghi số yêu cầu và số ảnh
- Vì sao: Người dùng đổi ý: muốn vị trí cũ, chỉ cần con số trên biểu tượng
- Ở đâu: ui: gyDemRail, bọc gyVe và moDA, kiểm 4 s một lần nếu GY chưa tải cho dự án đang mở (dự án tự mở lúc khởi động); gỡ gyTB, gyTom, gyMoBang, gyMoAnh, tbDong; tbDem về như 05b
- Đã thử: Đã thử máy chủ thử: dự án LON 12 yêu cầu chờ hiện 12, đánh dấu xong 1 yêu cầu còn 11, dự án không góp ý ẩn số, tải lại trang với dự án tự mở hiện 11 sau 5 s (lần đầu thiếu vì dự án tự mở không qua moDA, đã thêm kiểm định kỳ), chuông không còn mục Góp ý; 52/52; gói 05d
- Chưa xong: CHƯA thử trong app thật; số chỉ tính dự án đang mở; trang khách chưa dựng nên góp ý vào bằng gõ tay hoặc nhập tệp JSON, khớp theo tên file không đuôi

## PHN-13 · 05/12/2026 09:17 · Góp ý khách lên chuông Thông báo: mục Góp ý trong hộp chuông (số ảnh có góp ý, số yêu cầu chờ sửa, yêu cầu của ảnh đang mở, 8 ảnh chờ sửa đầu tiên bấm để mở ảnh và bảng góp ý, nút Mở bảng góp ý, nút Lọc dải ảnh chỉ ảnh chờ sửa); chuông hiện số ảnh chờ sửa màu kem khi không có tin mới; bỏ biểu tượng Góp ý ở cột trái
- Vì sao: Người dùng muốn đưa thông báo góp ý chỉnh sửa của khách lên chuông
- Ở đâu: ui: gyTB, gyTom, gyMoBang, gyMoAnh, tbDong, tbDem (số chờ sửa), gyVe và moDA bọc lại để tải và vẽ lại chuông, riGY ẩn
- Đã thử: Đã thử máy chủ thử dự án 40 ảnh, 12 ảnh có góp ý: chuông hiện 12, danh sách đúng, ảnh đang mở hiện 2 yêu cầu (chờ / xong); bấm dòng L09 mở đúng ảnh và bảng góp ý (lần đầu hỏng: mở ảnh tự thu bảng trái nên bảng góp ý bị ẩn, sửa bằng chờ moI xong rồi mới mở bảng); nút Mở bảng góp ý mở cả khi bảng trái đang thu; lọc ra 12 ảnh; dự án không góp ý thì không có số, ghi chưa có góp ý; 52/52; gói 05c
- Chưa xong: CHƯA thử trong app thật; số trên chuông chỉ tính dự án đang mở

## PHN-12 · 05/12/2026 08:11 · Kéo thư mục vào cửa sổ = luôn tạo dự án MỚI, trùng tên tự thêm (2),(3); nút ＋ trên cùng chỉ tạo dự án mới
- Vì sao: Lỗi 05/12: bản 2 (fb2437) bị thêm 464 jpg render/PHUC 1 vì ＋ khi đang mở dự án gọi themDA (thêm vào dự án đang mở), giao diện không hề có kéo thả
- Ở đâu: loop_retouch_app.py: gan_keo_tha (pywebview 6.2 DOMEventHandler drop → pywebviewFullPath → nhanKeoTha); loop_retouch.py: ten_du_an_khong_trung, tao_du_an(doi_ten_trung) không tạo dự án rỗng, /du_an/tao trả ten; ui: nhanKeoTha/taoTuThuMuc, lớp phủ #keoPhu, chặn thả lặp 3 s
- Đã thử: Đã thử máy chủ thử: thả PHUC 2 trùng tên → PHUC 2 (2),(3); thả lặp ngay bị bỏ; thư mục rỗng bỏ qua; dự án cũ giữ 629/1093; cửa sổ pywebview bản sao: num_listeners=1, nhanKeoTha có; 52/52; gói 05a
- Chưa xong: CHƯA thử kéo thật từ Finder vào cửa sổ (chỉ mô phỏng lời gọi); 464 jpg trong bản 2 chưa gỡ (người dùng tự bỏ khỏi dự án)

## PHN-11 · 05/12/2026 04:02 · Giao diện gọn: Góp ý khách thành biểu tượng ở cột trái ngay dưới Claude (mở ở bảng trái, không còn thẻ bên phải); biểu tượng Claude đổi thành hình tia sáng màu cam; ẩn nút “✦ Tự động” ở thanh trên; chuông thông báo cạnh Xuất (số đỏ = có lỗi / cảnh báo) gom: tên dự án + số ảnh, tên ảnh, thông tin ảnh (cỡ, số mặt), trạng thái dựng (Đã áp đủ / ⚠ có bước lỗi – bấm xem chi tiết), mọi thongBao, alert, lỗi JS; thongBao nhỏ hiện ở góc trên phải thay vì đè dải ảnh; ẩn chữ demAnh / tenAnh / thongTin / dau-dung khỏi thanh dưới và trên ảnh; nút thanh dưới không bị bóp (cuộn ngang khi hẹp)
- Vì sao: người dùng: thanh dưới chữ tràn chồng nhau, muốn gọn; Góp ý khách để cạnh Claude
- Ở đâu: loop_retouch.py: bỏ thêm thẻ Góp ý khách vào GIAO_DIEN (if False); loop_retouch_ui.html: nTuDong ẩn, #nTB/tbThem/tbMo/tbVe/tbDem, thongBao ghi vào chuông, CSS .thongBao/.bar2, ICON_CLAUDE, riGY + bangGY + bọc bangTrai / veThan / gyVe
- Đã thử: bản sao 1440×900: cột trái riDA…riLS, riTL (Claude cam), riGY; bảng trái “Góp ý khách” hiện đúng ảnh đang mở, đổi ảnh tự cập nhật; bấm Cài sẵn thì GY tắt; Claude vẫn mở hộp; thẻ phải hết Góp ý khách; chuông: 2 thông báo, bảng hiện dự án / ảnh / Đang dựng, ⚠ Có bước lỗi; console không lỗi; thanh dưới 1440: vừa khít; 1280: trước khi sửa CSS “Chọn hết” đè “Đồng bộ”, sau sửa không đè, phần zoom cuộn ngang; node --check, 52/52; gói cài / cài lại bị chặn / hoàn tác thư mục giả
- Chưa xong: chưa: app thật; biểu tượng Claude là hình tia sáng tự vẽ (không phải tệp logo chính thức); lỗi phía máy chủ (Python) chưa vào chuông – chỉ lỗi giao diện + thông báo; gói nang_cap_2026-12-04o CHƯA CÀI (gộp 04n)

## PHN-10 · 04/12/2026 20:42 · Nhân đôi dự án (chuột phải dự án › Nhân đôi dự án (chỉnh màu khác)…): dự án mới dùng CHUNG ảnh gốc (chỉ chép danh sách đường dẫn), chép phiên chỉnh / sao / culling / góp ý khách; KHÔNG chép evoto_tien_do*.json, evoto_khung (tiến độ học thuộc dự án gốc); du_an.json có nhan_tu {id, ten}; chép vào thư mục .tam rồi đổi tên, du_an.json ghi sau cùng
- Vì sao: người dùng muốn thử màu khác cho cùng bộ ảnh mà không ảnh hưởng dự án gốc
- Ở đâu: loop_retouch.py: nhan_doi_du_an, NHAN_DOI_CHEP, đường /du_an/nhan_doi; loop_retouch_ui.html: menuDA, nhanDoiDA
- Đã thử: bản sao dữ liệu PHUC 2 (8799): nhân đôi 629 ảnh, 629 phiên giống hệt gốc (tổng sha khớp), cùng anh/nguon; id lạ “../x” bị chặn; mở bản sao, DSC06478 nhiet_do_k 5000→3800, do_tuoi -30: chỉ phiên đó khác, dự án gốc vẫn 5000 / 0; ảnh dựng R/B trung bình gốc 161/93, bản sao 150/102, mở lại gốc vẫn 161/93; ảnh nhỏ dải ảnh dùng chung (ảnh gốc chưa chỉnh – đúng thiết kế); menu chuột phải có mục mới, tên mặc định “– bản 2”; xoá bản sao không đụng dự án gốc; node --check, 52/52; gói cài / cài lại bị chặn / hoàn tác thư mục giả. Lưu ý: mở ảnh ở dự án gốc tự lưu lại phiên (chỉ đổi giờ “luc”, nội dung giữ)
- Chưa xong: chưa: app thật; bản sao không mang tiến độ học Evoto – học lại / mượn màu chạy trên bản sao sẽ ghi vào bản sao; hai dự án xuất cùng thư mục thì tự đặt tên thư mục con theo tên dự án khi xuất nhiều dự án, xuất lẻ thì tự chọn thư mục khác; gói nang_cap_2026-12-04m CHƯA CÀI

## PHN-09 · 04/12/2026 20:33 · Hai nút cuối bảng phải cùng màu (bỏ nền vàng của Áp dụng), rộng bằng nhau, chữ ngắn: “Đặt lại bảng này” · “Áp dụng cho ảnh” (chọn nhiều: “Áp dụng cho N ảnh”)
- Vì sao: người dùng muốn gọn, đồng đều
- Ở đâu: loop_retouch_ui.html: hàng nút cuối bảng (#nutApChon bỏ class chinh), nhanNutApChon
- Đã thử: bản sao: 2 nút cùng nền rgb(42,46,46), cùng 135×32 px, mỗi nút 1 dòng; chọn 3 ảnh -> “Áp dụng cho 3 ảnh”; node --check, 52/52; gói cài / cài lại bị chặn / hoàn tác thư mục giả
- Chưa xong: chưa: app thật; gói nang_cap_2026-12-04l CHƯA CÀI

## PHN-08 · 04/12/2026 20:28 · Nút “Lưu cài sẵn mới” chuyển thành biểu tượng “Lưu cài sẵn” ở cột phải, dưới Góp ý khách; cuối bảng phải còn 1 hàng: Đặt lại bảng đang chọn + Áp dụng cho ảnh đang chọn
- Vì sao: người dùng muốn bảng phải gọn, bớt một ô
- Ở đâu: loop_retouch_ui.html: veTabs bọc thêm nút #nutLuuCS (gọi moLuu ở loi_chinh_anh.py), hàng nút cuối bảng, chữ hướng dẫn Cài sẵn
- Đã thử: bản sao: biểu tượng nằm cuối cột sau Góp ý khách, bấm mở đúng hộp Lưu cài sẵn (có Kiểm tra trước khi lưu); cuối bảng 1 hàng 2 nút; node --check, 52/52; gói cài / cài lại bị chặn / hoàn tác thư mục giả
- Chưa xong: chưa: app thật; gói nang_cap_2026-12-04k CHƯA CÀI

## PHN-07 · 04/12/2026 20:19 · Tab “Góp ý khách”: nhập yêu cầu sửa của khách cho từng ảnh (người gửi, 23 nút có sẵn nhóm A tự động / B xem kỹ / C làm tay, mức nhẹ–vừa–mạnh ×0,5/1/1,6, lời khách), trạng thái chờ / đã áp / làm tay / xong / từ chối; Áp = CỘNG vào thông số đang có, kẹp GIOI_HAN; áp mọi yêu cầu chờ cả dự án; lọc dải ảnh (chip ✕); nhập tệp JSON từ trang khách
- Vì sao: chuẩn bị cho dự án Trang khách (TAI LIEU/Ban giao - Trang khach.pdf, mức A/B/C): studio nhập góp ý vào Loop ngay, sau này trang khách xuất tệp cùng định dạng
- Ở đâu: gop_y_khach.py (mới: DANH_MUC, de_xuat, luu, xoa, nhap; tệp du_an/<mã>/gop_y_khach.json, khoá theo tên ảnh không đuôi); loop_retouch.py: xu_ly_gop_y, đường /gop_y/{ds,luu,xoa,de_xuat,ap_ds,nhap}, tab thêm vào GIAO_DIEN; loop_retouch_ui.html: veGopY, gyAp, gyApHet, gyNhap, datLocAnh(ds,nhan)
- Đã thử: Bản sao PHUC 2 (8799): DSC06478 Sáng hơn+Da mịn+Xoá vật -> chỉ đổi phoi_sang -0,73→-0,43, dm_min 100→130 (Da mới bật), xoá vật hiện “còn làm tay”; ⌘Z trả -0,43 và ghi đĩa; lời khách có <script> hiện dạng chữ; nhập tệp 4 yêu cầu: 3 vào, 1 tên ảnh không có -> báo, nhập lại không nhân đôi, mã nút lạ / người lạ bị lọc; áp cả dự án: ấm mạnh +640 K, thon mặt 32, mở mắt -> làm tay; lọc dải 4 ảnh; tải lại trang vẫn còn; console không lỗi; node --check, 52/52; gói thử cài / cài lại bị chặn / hoàn tác (xoá gop_y_khach.py) trên thư mục giả
- Chưa xong: chưa: app thật; khoanh vùng / chọn khuôn mặt (thon mặt, mịn da… đang áp cho mọi mặt trong ảnh); lượng mỗi nút là ước đoán từ bộ thử 20 ảnh, chưa chủ studio chấm; ảnh giao đổi tên (Sắp Xếp Hình) sẽ không khớp tên; gói nang_cap_2026-12-04j CHƯA CÀI

## PHN-06 · 04/12/2026 14:40 · Bảng phải gọn: một thanh cho mỗi việc, thanh Da mới kéo mạnh hơn
- Vì sao: bảng Chân dung ev_* trùng Da/Khuôn mặt/Mắt&Răng/Dáng (bật thì thay thanh kia); Da mới dm_* trùng thanh cũ; dm_* 200 chỉ gấp đôi phần học vốn nhẹ
- Ở đâu: loop_retouch.py: bo_ev_bat, doc_phien, bỏ append Chân dung, _gon_cay (cờ an), da_va_mau_mat_da_moi (DM_TONG tính theo hệ số); da_moi.py: muc/nguoc; loop_retouch_ui.html: anTrung
- Đã thử: đo 195 thanh trên DSC06388 2800 px (t73): 112 ổn, 50 yếu, 33 chết (phần lớn chết vì cần thanh khác bật hoặc nằm trong bảng Chân dung). LẦN ĐO ĐẦU (t67b/t71) SAI: chọn nhầm ảnh nhóm DSC06512 vì điều kiện tìm khớp chuỗi trong nguon_hoc – đừng dùng số đó. bo_ev_bat: 3 ảnh dự án 01/12 với 5 thanh ev khác 0 -> lệch 0. Da mới mặc định lệch 0 so với 04e; mức 200: dm_sang 14,8k->39,7k px p90 2,5->7,0; dm_min 2,3k->14k; dm_deu 0->3,5k; dm_than 15,7k->21,5k p90 3,9->11,1; dm_nhieu 0,1k->7k. 52/52; giao diện thử: hết thẻ Chân dung, Da mới bật thì ẩn min_da/da_evoto/sang_da, dm_van/toc/mat/net luôn ẩn trừ khi đã kéo
- Chưa xong: chưa: kéo dm_* dưới 100 khi ảnh có bản đồ chân dung vẫn không ăn (tông do bản đồ lo); chưa thử app thật; đổi tab không chậm (2–25 ms), chậm là dựng ảnh 0,9–2 s -> đợt 2 GPU

## PHN-05 · 03/12/2026 21:06 · xoá ảnh giữ vị trí dải ảnh; dựng sẵn 2 tấm kế theo bộ lọc; nhớ 8 lần dựng (gói 03o)
- Vì sao: xoá xong dựng lại cả dải với dangI cũ nên cuộn nhầm, tấm kế bỏ qua bộ lọc, ảnh nhỏ tải lại hết; mỗi tấm chờ dựng 1,5–3 s
- Ở đâu: loop_retouch_ui.html: goO, boAnhDs, veFilm, nhoTL; loop_retouch.py: chinh_co_nho, _khoa_dung, quen_dung, _dung_truoc, mo_anh(ke_i)
- Đã thử: trình duyệt, bản sao dự án 463 ảnh: xoá 1 / nhiều / tấm cuối / đang lọc sao / tấm không mở: vị trí lệch 0 px, số thứ tự khớp; chuyển tấm kế 1,5–3 s -> 0,15–0,35 s (đúng lúc chưa dựng xong ~1,2 s); 52/52, t17 trùng; HỎNG: khoá json 0 khác 0.0 -> trượt, phải đổi số thực
- Chưa xong: chưa đo app thật; nhảy xa ảnh chưa phân tích vẫn 3–7 s; chỉ dựng sẵn chiều đi tới

## PHN-04 · 03/12/2026 20:43 · dựng ảnh nhanh hơn, bớt phình bộ nhớ (gói 03n)
- Vì sao: Loop 8–9,5 GB, máy swap 31 GB (phần lớn do 10 máy chủ thử Claude bỏ quên ~37 GB); EVO-07 np.linalg.solve từng điểm ~0,5 s mỗi lần dựng; bộ đệm torch MPS không trả
- Ở đâu: lut_min.py: _trai; da_moi_mh.py: _chay (MPS_TRAN 1,5 GB); loi_chinh_anh.py: giai_ma_raw_mac (CacheIntermediates False)
- Đã thử: _trai 0,62 -> 0,15 s; đo sạch 8 ảnh: dựng lần đầu 2,6 -> 2,3 s, dựng lại 1,54 -> 1,1 s (trung vị); 15 ảnh 6,9 -> 4,6 GB; IOSurface đỉnh khi giải RAW 4,4 -> ~2,3 GB; RAW trùng md5 5/5; 14 ảnh thật lệch tối đa 1/255; 52/52; t17 trùng; cài/hoàn tác thư mục giả. HỎNG: BiSeNet qua CoreML -> chương trình sập (abort), bỏ; clearCaches() không trả thêm gì
- Chưa xong: chưa đo trong app thật; phan_tich vẫn ~1,8 s/ảnh; còn 1,5 GB GPU nạp mô hình cố định

## PHN-03 · 03/12/2026 17:14 · hướng dẫn mở gọn + ký hiệu MÃ từng tab, Chép lệnh /lr; thêm 10 mã tab
- Vì sao: người dùng quên cách làm, cần ra lệnh nhanh
- Ở đâu: loop_retouch_ui.html: HD, moHD, hdChep, hdGanNut (sửa tab nào sửa luôn HD)
- Đã thử: trình duyệt: 13 bảng phải + 5 bảng trái mở đúng, không lỗi console; cài/hoàn tác thư mục giả đạt
- Chưa xong: chưa bấm Chép lệnh trong app thật (WKWebView)

## PHN-02 · 03/12/2026 17:07 · tab Cắt: tự thẳng khung, gợi ý cắt giống tấm trước (Enter nhận + sang, → bỏ, C, T)
- Vì sao: cắt từng tấm lâu, tự thẳng cũ sai nhiều
- Ở đâu: cat_giong.py (mới); loop_retouch.py: goc_thang, cat_giong, tu_dong_cat; loop_retouch_ui.html: catVaoAnh, xongVaKe, hoiGiong
- Đã thử: độ nghiêng còn lại trung vị 1,19 -> 0,08° (cũ 1,03°) trên 22 ảnh nhiều đường dọc; góc máy RW2 477/477; gợi ý 0,03–0,13 s; 7 ảnh liền đều khung; chờ nhận diện mặt 2,5 s làm chậm -> bỏ chờ, tính lại sau
- Chưa xong: chưa chạy trong app thật; ảnh JPG / máy khác chỉ dựa đường dọc; chuyển ảnh 1,5–2 s lúc Evoto đang học; gói 03d chưa cài

## PHN-01 · 03/12/2026 · Giao diện cũ không đè màu vừa học
- Vì sao: lưu tự động 300 ms gửi thông số cũ
- Ở đâu: HOC_LUC, MO_LUC, /phien
- Đã thử / lưu ý: t7 đạt
