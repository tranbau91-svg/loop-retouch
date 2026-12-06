# Xoá thông minh
- neo: `loop_retouch/xoa_thong_minh.py`
- lịch sử trước 03/12/2026: `git log` + docs/*.md

## XOA-03 · 03/12/2026 18:10 · nút 🩹 Tìm & xoá vật đã nhớ ở đầu Thư viện ảnh: dò cả dự án / ảnh chọn, tự xoá, dừng được, duyệt ảnh chưa chắc, lấy lại từng ảnh / tất cả
- Vì sao: mở từng tấm mới tự xoá, mất công
- Ở đâu: loop_retouch.py: /xoa/bo, /xoa/nho them; ui: XD, chayXD, veXD, xdGhep
- Đã thử: 17 RW2 phông hồng, 2 vật: 14/14 ảnh có vật được xoá, 2 ảnh không có không đụng, 29 s/16 ảnh; lấy lại, dừng, dò lại, ảnh đang mở đều đúng; 52/52, 9 mã băm trùng
- Chưa xong: chưa thử app thật, dự án vài trăm ảnh; ảnh đã có phiên thì Evoto bỏ qua; danh sách lượt dò mất khi thoát app

## XOA-02 · 03/12/2026 17:48 · khung vật kéo ngay trên ảnh + mục hình Vật cần xoá (tắt/bật, bỏ từng vật), Chỉ vật trong khung, dời thanh trên/dưới
- Vì sao: tô cọ lâu, không thấy đang nhớ vật nào
- Ở đâu: loop_retouch.py: xoa_khung,xoa_hinh; ui: veDsVat,xongKhungXoa,xnVat,taiHinhXoa
- Đã thử: kéo khung thật trên P1399777: PANA3905 83%, P1399861 100%, ảnh không có cây không đụng; 2 vật -> P1399810 99%, 84%; tắt/bật/bỏ vật đúng; khung chứa người được chừa
- Chưa xong: GrabCut trên vải hồng lấy dư nền quanh cây (vẫn sạch); chưa thử app thật

## XOA-01 · 03/12/2026 17:45 · nhớ vật cố định đã xoá, tự xoá ở tấm kế; Xoá ở N ảnh đang chọn; Dò lại / Quên vật
- Vì sao: vật nền (cây sắt, đèn) lặp lại ở nhiều ảnh, tô từng tấm lâu
- Ở đâu: vat_giong.py: mau,khop_nen,tim,_tim; xoa_thong_minh.py: lam_sach,mat_na (nét đa giác v); loop_retouch.py: mau_vat,xoa_theo_nho,/xoa/nho; ui: XN,xoaVaoAnh,xoaNhieu
- Đã thử: TT 26.11 cây trắng phông hồng 17 ảnh: 14/14 ảnh có cây đúng chỗ, 2 ảnh không có cây không đụng; đèn P1076522 và P1410384 đúng; 0,3–0,6 s/ảnh trong giao diện; ngưỡng 60 tự xoá, 40 gợi ý. HỎNG: chỉ so đen trắng -> ảnh lệch góc khoanh nhầm mảng vải 61 điểm (đã thêm so màu + vùng dò 88 px + dò nhiều cỡ); chừa đốm khác nhỏ -> xoá lỗ chỗ
- Chưa xong: LaMa còn vệt mờ trên vải nếp; góc máy khác hẳn không nhận ra; chưa thử trong app thật

