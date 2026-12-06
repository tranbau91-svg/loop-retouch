# Kế hoạch nâng cấp toàn diện Loop Retouch – 04/12/2026

Nguồn: người dùng báo (da xấu, ảnh cháy / tối không tự kéo, loang lổ trên mặt, bảng điều khiển rối, xem chậm và không nét).
Số đo dưới đây là đo thật trên bộ xuất `SAMSUNG DEN/LUAN + NHU /EVOTO` (A = Evoto chỉ màu, B = Evoto màu + da,
C = đầy đủ, 24 ảnh, PHUC 2).

## Đánh giá từng phần và nguyên nhân gốc

| Phần | Đo được | Nguyên nhân gốc |
|---|---|---|
| **Da** | Loop làm da lên chính ảnh A: sẹo mụn, lỗ chân lông còn nguyên (ảnh so sánh 3 cột). Tông da: Evoto đổi 2,73 ΔE, Loop kéo về được 17 % (2,26). Chi tiết đỏ nhỏ bị làm bệt 25–34 %. | Mô hình da (da_moi_mh) học từ cặp "màu Loop ↔ ảnh Evoto xuất" – màu và hình lệch nhau, mô hình học lẫn; chỉ học vân li ti (< 1/10 mặt), nhìn được ~1/13 mặt nên không xoá được mụn / sẹo cỡ vừa; tông da theo quy tắc cố định 50 ảnh. |
| **Sáng / tối** | Ảnh mượn màu lệch ΔE ~4,8 so với Evoto (tự học 1,3). | Bảng màu học từ ảnh mẫu áp thẳng lên ảnh sáng / tối khác: không chuẩn hoá phơi sáng theo mặt trước khi áp màu, không kéo vùng cháy từ phần dư RAW. |
| **Loang lổ** | Chưa có ảnh ca cụ thể. | Giả thuyết cần kiểm: bảng màu 3D học thưa (ít điểm da) tạo vệt; bản đồ vùng / bản đồ sáng tối chân dung học từ khung chụp màn hình bị lệch. |
| **Tốc độ / độ nét** | Kéo thanh: ảnh 900 px (0,09 s) JPEG 85 → mờ trên màn hình Retina. Thả tay: 1800 px 0,9–1,9 s, 2800 px 2 s. Bước da 0,65 s chạy lại cả khi chỉ kéo phơi sáng. | Mỗi lần đổi thanh, máy chủ Python dựng lại cả chuỗi trên CPU rồi gửi JPEG. Evoto chỉnh toàn ảnh bằng GPU ngay trên màn hình. |
| **Bảng điều khiển** | Nhiều nhóm thanh trùng ý, đặt theo lịch sử thêm tính năng. | Không có bảng "Cơ bản" kiểu Lightroom; thanh da cũ và Da mới chồng nhau. |

## Thứ tự làm (mỗi đợt có số đo đạt / không đạt trước khi đóng gói)

1. **Da học thẳng từ A → B** (đợt này): tạo dữ liệu từ mọi thư mục bộ xuất có A và B (không cần RAW); mô hình lớn hơn
   (4 tầng, nhìn ~1/4 mặt), học TOÀN BỘ phần Evoto đổi trên da (xoá mụn, đều màu, sáng da), giữ vân.
   Đạt khi: trên ảnh không dùng để học, ΔE da so với B ≤ 1,2 (A: 2,73, Loop hiện tại: 2,26), mụn / sẹo mất như B
   khi nhìn bằng mắt, vân da không bệt (độ đậm vân trong ±10 % của B). Người dùng xuất thêm bộ thì học lại, mạnh hơn.
2. **Xem nhanh và nét**: tách lớp – lớp da / chân dung tính một lần cho mỗi ảnh (chỉ tính lại khi đổi thanh da);
   phần chỉnh toàn ảnh (phơi sáng, tương phản, cân trắng, bảng màu 3D, đường cong, HSL) chạy GPU ngay trong trang
   (WebGL) ở đúng độ phân giải màn hình. Đạt khi: kéo thanh ≥ 30 khung / s, ảnh xem đúng điểm ảnh màn hình.
3. **Sáng / tối tự kéo**: chuẩn hoá phơi sáng theo da mặt về ảnh mẫu trước khi áp màu; kéo vùng cháy từ phần dư RAW;
   nâng vùng tối. Đạt khi: ảnh mượn màu lệch ≤ 3 ΔE (hiện 4,8), không tăng điểm cháy trên mặt.
4. **Bảng điều khiển mới**: Cơ bản (≈ 10 thanh như Lightroom), Màu (HSL), Da (3–4 thanh theo mô hình mới), Chân dung,
   Nâng cao (ẩn). Làm sau đợt 2 vì thanh mới chạy GPU.
5. **Loang lổ**: cần người dùng chỉ 3–5 ảnh bị; đo độ loang da trước / sau từng bước để tìm bước gây ra, sửa đúng bước đó.

Luật giữ nguyên: Loop đang chạy thì làm trên bản sao rồi đóng gói; ảnh gốc không bao giờ bị ghi; GFPGAN mặc định tắt.
