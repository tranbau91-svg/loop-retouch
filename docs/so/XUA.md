# Xuất ảnh, EXIF, chạy song song
- neo: `loop_retouch/loop_retouch.py:xuat_mot,xuat_bo,xuat_theo_cs,exif_xuat`
- lịch sử trước 30/11/2026: `git log` + docs/*.md (không chép lại)

## XUA-13 · 05/12/2026 15:27 · Góp ý khách: nút Xuất ghi đè vào thư mục giao – ảnh có góp ý đã sửa xong (mọi yêu cầu Đã áp hoặc Xong, bỏ Từ chối) xuất GHI ĐÈ file cùng tên trong thư mục ảnh đã giao; khớp tên không đuôi không phân biệt hoa thường, giữ đuôi và cạnh dài file cũ (không phóng to); file cũ chép vào _ban_cu_loop/<giờ>/ rồi mới thay nguyên tử; ảnh chưa có file cũ vẫn xuất JPEG đủ cỡ; báo cáo _bao_cao_giao.txt và BAO CAO XUAT dời vào đó; nhớ thư mục giao theo dự án (gop_y_khach.json thu_muc_giao)
- Vì sao: người dùng muốn sau khi sửa theo góp ý thì thay đúng file đã giao
- Ở đâu: loop_retouch.py: xu_ly_gop_y giao_xem giao_xuat, _giao_gop_y; kiem_xuat.py: xuat, ghi_de_giu_cu; gop_y_khach.py: thu_muc_giao, chi_muc_giao, da_sua_xong; ui: gyGiao
- Đã thử: thử dữ liệu tạm 5 ảnh: chặn thư mục gốc; A01.JPG, b02.jpg (900px giữ 900px), C03.tif (ra TIFF) ghi đè, bản cũ khớp từng byte; D04 file mới; E05 còn Chờ sửa không đụng; gốc nguyên sha; không còn file tạm; lần đầu BAO CAO XUAT nằm trong thư mục giao -> đã dời vào _ban_cu_loop; bộ kiểm thử 52/52; JS node --check OK; gói 05k thử cài, chặn cài lại, hoàn tác OK
- Chưa xong: chưa thử trên Loop thật và giao diện thật; ảnh xuất ra kiểu ca_hai không hỗ trợ ghi đè (dùng 1 định dạng theo đuôi file cũ); file cũ trong thư mục con không được khớp (chỉ tầng đầu)

## XUA-12 · 05/12/2026 08:46 · Tiến độ xuất chuyển từ thanh nổi góc phải vào đầu hộp chuông Thông báo (luôn ở đó khi đang xuất), chuông có vạch tiến độ nhỏ (cam khi tạm dừng); thêm Tạm dừng / Tiếp tục thật cho cả Xuất trực tiếp và Hàng chờ, nút Huỷ và Hàng chờ… giữ nguyên
- Vì sao: Người dùng muốn thanh xuất nằm trong mục thông báo và đủ chức năng tạm dừng tiếp tục
- Ở đâu: loop_retouch.py: XUAT.tam_dung/dung_tu, dat_tam_dung (dời mốc giờ khi tiếp tục để ước tính không sai), _xuat_viec.mot chờ khi tạm dừng, tien_do_xuat trả tam_dung, route /xuat_tam_dung (thêm vào _KHONG_DOI_DUNG để không mất ảnh đã dựng), /hang_xuat/dung và chay và /xuat_huy bỏ tạm dừng; hang_xuat.py: mot chờ X.tam_dung, trang_thai trả tam_dung; ui: thanhXuat vào hopTB qua tbHop, xuatDungVe, tamDungXuat, #tbVach
- Đã thử: Đã thử máy chủ thử 40 ảnh 12 MP: hàng chờ tạm dừng đứng ở 4/40 suốt 11 s, tiếp tục chạy, còn lại 79 s rồi 46 s (không cộng thời gian dừng); Huỷ hàng chờ giữ mục ở 10/40 trạng thái chờ; xuất trực tiếp 20 ảnh 3 luồng: tạm dừng thì 3 ảnh dở xuất nốt (11 lên 13) rồi đứng, Huỷ được 16/20; hết xuất vạch chuông tắt; 52/52; gói 05b
- Chưa xong: CHƯA thử trong app thật với ảnh RAW; tạm dừng không tự hết khi thoát Loop (chỉ trong bộ nhớ, mở lại là chạy bình thường). Ghi chú: bản ghi XUA-11 bị cắt sai cột vì dấu gạch đứng trong moXuatNhieu(id hoặc ids, pham) – nội dung đúng: đã thử 3/3 ảnh xuất, lần 2 ra _2 không đè, gốc shasum OK

## XUA-11 · 05/12/2026 08:11 · Hàng chờ xuất nhận thư mục ngoài: kéo thả vào hộp Hàng chờ hoặc nút 📁 Thêm thư mục… → tạo dự án mới (tên không trùng) → mở hộp thêm hàng chờ chọn sẵn dự án đó, phạm vi Tất cả ảnh
- Vì sao: Người dùng muốn xuất thư mục ngoài mà mọi dữ liệu không đổi
- Ở đâu: ui: hangThuMuc, nhanKeoTha (hopHang mở), moXuatNhieu(id
- Đã thử: ids, pham)
- Chưa xong: Đã thử: 3/3 ảnh xuất, xuất lần 2 cùng chỗ ra T0_2.jpg… không đè; ảnh gốc shasum OK, thư mục gốc không thêm file; 52/52; gói 05a

## XUA-10 · 04/12/2026 19:22 · bổ sung XUA-09 (đã bỏ): bản giới hạn bộ đệm làm ẢNH RA KHÁC – 8/8 ảnh lệch tối đa 24–46 mức, 0,6–4,5 % điểm ảnh lệch >2; bản cũ chạy 2 lần trùng từng điểm ảnh (0 lệch)
- Vì sao: trả lời người dùng hỏi hiệu quả
- Ở đâu: mat_na_ai.py: nguoi
- Đã thử: đo lại bản cũ lần 3: 91,1 s (trước 60–68 s) -> thời gian đo dao động lớn, kết luận 'chậm 25 %' chưa chắc; chưa rõ vì sao ảnh đổi (số lần tính mặt nạ như nhau)
- Chưa xong: không làm tiếp

## XUA-09 · 04/12/2026 18:34 · THẤT BẠI – bỏ: giới hạn bộ đệm mặt nạ người cỡ gốc (chỉ giữ 3 mục lớn) để xuất không tràn RAM; KHÔNG cài
- Vì sao: Loop xuất PHUC 2 chiếm 14–17 GB, swap 3,6–4,3 GB, xuất chậm đoạn DSC07096–07183
- Ở đâu: mat_na_ai.py: nguoi (_NGUOI, _NHAN), loop_retouch.py: _nguoi_cho_nen
- Đã thử: bộ đệm sau 8 ảnh 3,0 GB -> 1,1 GB, số lần tính mặt nạ như nhau (8/8) NHƯNG xuất 8 ảnh 3 luồng chậm hơn: mới 81,7 / 76,1 s, cũ 62,4 / 60,2 s (đo xen kẽ), nén / giải nén bộ nhớ nhiều hơn – nghi mặt nạ cũ gần toàn 0 được macOS nén rẻ, còn giải phóng rồi cấp lại mảng lớn thì tốn. Nguyên nhân THẬT của đoạn chậm: ảnh đông người – 12–13 mặt 27–35 s/ảnh, 2–6 mặt 13–21 s/ảnh (DSC07112/07131/07152 vs 07401/07506/07635/07732)
- Chưa xong: chưa làm: tăng tốc theo số mặt (Da mới, mặt nạ người chạy lại từng mặt)

## XUA-08 · 04/12/2026 16:48 · xuất nhanh hơn: ảnh có bước 'chân dung học từ Evoto' hỏng vì chép nhầm / thiếu tệp không dựng lại lần 2 (gói 04h)
- Vì sao: log 16:31: 3 ảnh PHUC 2 mỗi ảnh dựng 2 lần ~40 s; dựng lại hỏng y hệt vì kiểm dấu ảnh cố định (06350/51/54/58/59 mang cd_tep của DSC06352)
- Ở đâu: kiem_xuat.py: xuat
- Đã thử: 6 ảnh PHUC 2 3 luồng 62 s -> 40,6 s, ảnh lỗi chân dung 40 s -> 20 s, ảnh ra trùng từng điểm ảnh bản cũ (6/6); 30 ảnh 218 s (7,3 s/ảnh), RAM không phình; 2 luồng 106,8 s / 3 luồng 97,9 s (12 ảnh), đỉnh RAM 8,1 / 8,7 GB -> giữ 3 luồng; 52/52; cài / hoàn tác trên bản giả. Thấy thêm: app thật 13:27 6 ảnh/phút -> 14:15 2 ảnh/phút, máy dùng swap 6 GB / 7 GB, Loop rỗi 5,6 GB – nghi thiếu RAM (Evoto / trình duyệt mở cùng), chưa chứng minh
- Chưa xong: chưa thử app thật; chưa làm: lưu phân tích mặt ra đĩa (~4 s/ảnh, chạy lần lượt), tối ưu Da mới (~4–5 s) và bảng màu (~3 s) mỗi lần dựng

## XUA-07 · 04/12/2026 07:34 · không chặn xuất: xuất hết, ảnh có vấn đề vào danh sách xem lại (thay trong gói 03t, 03t chưa từng cài)
- Vì sao: người dùng yêu cầu 04/12, XUA-06 chặn là hiểu sai ý
- Ở đâu: kiem_xuat.py: xuat, truoc, canh; loop_retouch.py: _xuat_mot_goc, _xuat_viec; hang_xuat.py: _xuat_anh
- Đã thử: 9 kiểu lỗi dựng đều ra tệp + ghi đúng; tệp rỗng ghi 2 lần hỏng thì báo lỗi; hàng chờ 7/7 ra đủ, 3 ảnh trong danh sách; điểm ảnh trùng cách cũ; 52/52
- Chưa xong: chưa thử app thật; hàng chờ vẫn đợi lượt học chưa xong (Xuất luôn để bỏ qua)

## XUA-06 · 04/12/2026 07:28 · chỉ xuất khi mọi bước chỉnh đã áp, dựng lại 1 lần, không được thì giữ lại; báo cáo BAO CAO XUAT - <dự án>.txt (gói 03t)
- Vì sao: bước hỏng lúc dựng bị nuốt (da._LOI), ảnh thiếu bước vẫn xuất
- Ở đâu: kiem_xuat.py (mới): xuat, truoc, bao_cao, _So; loop_retouch.py: xuat_mot, _xuat_viec; hang_xuat.py: _xuat_anh, _lam; ui: hqVe
- Đã thử: tiêm 10 kiểu lỗi đều chặn / ghi đúng; hàng chờ 7 ảnh song song 1 ảnh hỏng chỉ ảnh đó bị giữ, Thử lại ra đủ; 18 ảnh thật 3 dự án không chặn nhầm; điểm ảnh trùng cách cũ; 9 mã băm không chỉnh trùng code cũ (t17 lấy 3 file đầu _hoc_anh nên mã đổi khi học thêm); 52/52. HỎNG: lúc đầu coi ảnh chỉ có dáng là đã chỉnh -> xét riêng thanh màu
- Chưa xong: chưa chạy app thật; ảnh quá đen / trắng chỉ báo, vẫn xuất

## XUA-05 · 03/12/2026 22:11 · mở lại Loop thì hàng chờ tự chạy tiếp (gói 03r)
- Vì sao: Loop tắt đột ngột phải bấm Chạy
- Ở đâu: hang_xuat.py: tu_chay_tiep, _luu; loop_retouch.py: khoi_dong; ui: dòng goi /hang_xuat/tt
- Đã thử: kill -9 rồi mở lại 2 lần: đủ 14 ảnh, không trùng; bấm Dừng rồi mở lại thì không tự chạy; 3 lần mở liền không xong ảnh nào thì thôi tự chạy; 52/52
- Chưa xong: chưa thử app thật / mất điện thật

## XUA-04 · 03/12/2026 22:02 · hàng chờ xuất kiểu Media Encoder: dự án đang học Evoto / AI thì chờ xong tự xuất (gói 03q)
- Vì sao: người dùng cần xuất A, B, C khi C còn chạy
- Ở đâu: hang_xuat.py (mới): ban, _tho, _lam, them, xu_ly; loop_retouch.py: /hang_xuat/, TDAI.ma; loop_retouch_ui.html: themHang, moHang, hqVe
- Đã thử: A 4, B 4, C 10 ảnh thật: chờ hết / chạy ngầm, C tạm dừng học thì chờ, kill -9 giữa chừng rồi chạy tiếp, Dừng / Chạy: đủ 18 ảnh, không trùng, không ảnh dở; giao diện đạt; 52/52, t17 trùng
- Chưa xong: chưa chạy app thật, chưa thử Evoto học thật (mô phỏng trạng thái); dò xoá vật chạy theo trang không được coi là đang bận; thoát Loop thì hàng chờ dừng, mở lại bấm Chạy

## XUA-03 · 03/12/2026 21:50 · xuất nhiều dự án một lượt, mỗi dự án 1 thư mục tên dự án; Loop mở thì máy không ngủ (gói 03p)
- Vì sao: người dùng cần
- Ở đâu: loop_retouch.py: xuat_nhieu_da, _xuat_viec, ten_thu_muc_da; loop_retouch_ui.html: moXuatNhieu, guiXuatNhieu; loop_retouch_app.py: giu_may_thuc
- Đã thử: 3 dự án 10 ảnh (tên có / :, 2 tên trùng khác hoa thường, 1 file mất): đúng thư mục, báo lỗi đúng ảnh mất, 6 ảnh 2 dự án trùng từng điểm ảnh + EXIF với xuất từng dự án; chặn xuất chồng; pmset thấy PreventUserIdleSystemSleep, thoát là hết; 52/52; HỎNG: tên hàm xnDem/xnO trùng phần xoá vật -> đổi nhieu*
- Chưa xong: chưa chạy app thật; gập nắp vẫn ngủ; xuất lại vào cùng chỗ sinh _2

## XUA-02 · 03/12/2026 · Thiếu dữ liệu thì báo, không xuất sai; giữ cố định dự án
- Vì sao: xuất ra ảnh không màu, không báo
- Ở đâu: thieu_du_lieu, xuat_mot, xuat_bo
- Đã thử / lưu ý: t7: đổi dự án giữa chừng đạt

## XUA-01 · 01/12/2026 · Giữ EXIF, xuất song song 3 luồng, Huỷ + thời gian còn lại
- Vì sao: mất EXIF, chậm
- Ở đâu: xuat_bo, exif_xuat
- Đã thử / lưu ý: giống từng điểm ảnh bản tuần tự
