# Loop AI Retouch – Báo cáo Giai đoạn 1 → 5

Thực hiện đêm 2026-10-29 (21:53 → 22:30, +07) theo uỷ quyền của người dùng. Mỗi giai đoạn: viết code → chạy toàn bộ test →
kiểm tra trực quan trên ảnh thật (chỉ trên máy, kết quả trong thư mục tạm, không đưa ảnh khách vào dự án) → commit.

| Commit | Nội dung |
|---|---|
| `119518d` | Trạng thái trước khi làm Retouch (39 test). Bản zip + `.loopstyle` ở `/Volumes/SAMSUNG DO/PHAN MEM/Claude/_Backups/` |
| `b42a9b3` | GĐ1 – phiên chỉnh sửa non-destructive, Undo/Redo, Ánh sáng & màu, LUT, tab ④ |
| `f6a4404` | GĐ2 – retouch da mặt |
| `50d88b1` | GĐ3 – dáng khuôn mặt, mắt/răng/môi |
| `e4cfdb6` | GĐ4 – dáng cơ thể, kéo dài chân, mịn da toàn thân |

Khôi phục bất kỳ mốc nào: `git checkout <commit>` (hoặc giải nén file zip trong `_Backups`).

## 1. Đã làm gì

**Tab ④ “Chỉnh sửa / Retouch”** trong cửa sổ hiện có (3 tab cũ giữ nguyên). Mỗi nhóm thao tác là một trang thanh
trượt tự dựng; Undo/Redo, Về ảnh gốc, Trước/Sau (chia đôi/cạnh nhau), xuất ảnh, xuất cả bộ cùng thiết lập, tuỳ chọn xoá GPS.
Phiên chỉnh được tự lưu (`sessions/<dấu vân tay ảnh>.json`) và tự khôi phục khi mở lại ảnh.

Thứ tự pipeline (cố định): **Dáng cơ thể → Kéo dài chân → Dáng khuôn mặt → Da → Mắt·Răng·Môi → Phong cách đã học → LUT → Ánh sáng & màu**.

| Nhóm | Tính năng | AI / truyền thống |
|---|---|---|
| Ánh sáng & màu | Phơi sáng (EV, vai mềm), tương phản, vùng sáng/tối (cục bộ), điểm trắng/đen, nhiệt độ, tint, vibrance (bảo vệ da), bão hoà, HSL 8 dải | Truyền thống |
| LUT | `.cube` 3D, nội suy tam tuyến tính, cường độ 0–100% | Truyền thống |
| Phong cách | Hồ sơ AI Style Learning đã học | Thống kê (không huấn luyện mô hình) |
| Da mặt | Làm mịn giữ texture (tách tần số + guided filter 2 thang), chi tiết bề mặt, xoá mụn/đốm, đều màu, quầng thâm, bóng dầu, sáng da (≤ +6 L*) | Định vị: Face Landmarker (AI). Xử lý: truyền thống |
| Da toàn thân | Mịn da cổ/vai/tay | Mặt nạ: Selfie Multiclass (AI). Xử lý: guided filter |
| Mắt·Răng·Môi | Sáng lòng trắng, chi tiết mống mắt, trắng răng, độ đậm môi – chỉ màu | Landmark (AI) + chỉnh Lab |
| Dáng mặt | Thon mặt, cằm, mắt to, cánh mũi – biến dạng, **mặc định tắt** | Landmark (AI) + liquify giải tích |
| Dáng cơ thể | Thon eo (≈ −12% ở mức 100), thon thân/hông – **mặc định tắt** | Pose Landmarker + mặt nạ người (AI) + remap |
| Kéo dài chân | Tối đa 8% chiều dài chân, giữ nguyên kích thước ảnh – **mặc định tắt** | Pose (AI) + ánh xạ dọc đơn điệu |

Không có mô hình nào được huấn luyện/fine-tune. Mô hình AI dùng (đều chạy offline, CPU):
YuNet, Face Landmarker (có sẵn từ Loop AI Culling) và Pose Landmarker heavy, Selfie Multiclass 256 (tải đêm nay vào
`~/Library/Application Support/LoopStyleLearning/models/`, SHA-256 ghi trong log commit GĐ4). **Không cài/nâng cấp thư viện nào**.

## 2. Đã xác minh (code + chạy thật)

- **100/100 test đạt** (98 trong bộ chuẩn + 2 test chạy trên ảnh thật của bạn qua `LOOP_TEST_FACE`/`LOOP_TEST_BODY`).
  Chi tiết: `docs/TEST_REPORT.md`.
- Tham số mặc định → ảnh ra **bằng đúng** ảnh gốc (so sánh mảng); ảnh gốc khoá chỉ-đọc trong phiên; xuất không ghi đè
  nguồn (SHA-256 không đổi); giữ độ phân giải, orientation, 16-bit; tuỳ chọn xoá GPS hoạt động.
- Undo/Redo khôi phục chính xác tham số và pixel; “Về ảnh gốc” cũng hoàn tác được; kéo thanh trượt liên tục được gộp
  thành 1 bước; lịch sử giới hạn 100 bước.
- Preview khớp export: ánh sáng & màu – trung bình < 0,5/255, p99 < 2/255; da/dáng mặt – trung bình < 1,5–2/255.
- Da: mắt/lông mày/môi thay đổi < 2/255 ở mức tối đa; nền ngoài vùng mặt giữ nguyên tuyệt đối; đốm mụn giảm ≥ 65%
  độ tương phản; loang lổ (0,7–2,5% bề rộng mặt) giảm ≥ 40% trong khi lỗ chân lông giữ ≥ 80%.
- Biến dạng: chống gập (định thức Jacobian ≥ 0,35), ngoài vùng tác động giữ nguyên tuyệt đối; thon eo giảm bề rộng eo,
  không đổi đầu/chân; kéo chân giữ nguyên thân trên tuyệt đối.
- Kiểm tra trực quan trên 2 ảnh áo dài thật của bạn (chân dung nghiêng ¾ và toàn thân trong tiệc):
  da mịn tự nhiên, không vệt; dáng mặt không méo; tay/cổ mịn còn ren áo giữ nguyên; thân người tìm được dù chỉ chiếm ~20% khung.
- Hiệu năng (ảnh thật phóng lên 24 MP, M1 Pro): preview lần đầu (gồm AI) 1,9 s; mỗi lần kéo thanh trượt 0,22 s;
  xuất full-res với tất cả nhóm da + mặt + ánh sáng 10,9 s; RAM đỉnh ≈ 3,0–3,4 GB (gồm cả bản ảnh phóng to để đo).
  Ánh sáng & màu riêng: preview 1800 px 0,24 s, xuất 24 MP 5,4 s.

**Lỗi phát hiện nhờ kiểm tra và đã sửa trong đêm:** mặt nạ da bỏ sót má phía xa ở mặt nghiêng (gây vệt lệch tông);
viền mềm của mặt nạ quầng thâm lan vào mắt; chữa mụn bị chính đốm mụn kéo tối nền; Pose bỏ sót người nhỏ trong ảnh
toàn cảnh (thêm dò lại theo khuôn mặt YuNet); **kéo chân khi không thấy bàn chân đẩy mất logo “HAYDAY MEDIA” ở đáy ảnh**
→ nay mặc định từ chối; thông báo “đã khôi phục phiên” bị ghi đè; ký tự `&` hiển thị sai trong nhãn.

## 3. Chưa xác minh

- Ảnh RAW thật, ảnh 45–60 MP, ảnh nhiều người (≥ 3) và ảnh nhóm đông, váy cưới xoè rộng thật, ảnh có kính/khẩu trang.
- Chất lượng thẩm mỹ theo đánh giá của nhiếp ảnh gia Loop (mới chỉ tôi tự xem trên 2 ảnh đã được retouch sẵn).
- Giao diện chỉ thử ở chế độ offscreen + chụp màn hình; chưa thao tác chuột thật trên màn hình.
- Độ ổn định của Pose/Face Landmarker với ánh sáng rất tối, ngược sáng, tư thế ngồi/nằm.
- Khuyết điểm lớn (sẹo, nốt ruồi to > 3,5% bề rộng mặt) – thuật toán cố ý không xoá.

## 4. Giả định kỹ thuật & giới hạn đã biết

- “Đều màu da” làm nhạt má hồng trang điểm (vì coi chênh màu là loang) – nên dùng ≤ 40 với ảnh trang điểm đậm.
- Thon eo/thân co ngang cả nền trong cửa sổ quanh người: nền có cột/cửa thẳng có thể cong nhẹ; engine tự giảm 40% biên
  độ khi thấy ≥ 2 đường thẳng gần người và giảm 50% khi có người khác sát bên, nhưng không sửa nền (cần inpainting – GĐ5).
- Kéo chân áp dụng toàn chiều ngang: người khác đứng ở độ cao khác cũng bị giãn (có cảnh báo).
- Dáng mặt với mặt nghiêng mạnh: landmark phía xa kém chính xác hơn → nên dùng nhẹ tay.
- MediaPipe trên macOS chỉ chạy CPU; MPS chưa được dùng (chưa có mô hình PyTorch nào trong pipeline).
- Mô hình Pose/Segmenter tải từ Google (storage.googleapis.com/mediapipe-models) – giả định là bản chính thức.

## 5. Bước tiếp theo đề xuất & tiêu chí nghiệm thu

| GĐ | Nội dung | Tiêu chí nghiệm thu |
|---|---|---|
| Duyệt GĐ1–4 | Bạn thử trên 20–30 ảnh cưới thật (studio + ngoại cảnh, có ảnh nhóm, váy rộng) | Liệt kê ca lỗi cụ thể; ≥ 90% ảnh dùng được ở mức chỉnh mặc định đề xuất |
| 5 | Inpainting (LaMa ONNX hoặc CoreML) để: sửa nền sau khi thon người, xoá tóc con, nếp nhăn phông/váy, xoá vật thừa | Không tăng RAM > 5 GB ở 24 MP; vùng sửa không lộ vệt lặp; cần đánh giá license mô hình |
| 6 | Plugin GFPGAN (venv riêng, Apache-2.0) cho mặt mờ/nhỏ; kiểm tra giữ nhận dạng bằng SFace | Độ tương đồng SFace trước/sau ≥ ngưỡng; tắt mặc định; thiếu plugin không crash |
| + | Preset retouch lưu thành hồ sơ (dùng lại kho SQLite), áp cho cả bộ, xuất XMP | Cùng preset cho kết quả nhất quán giữa các ảnh của một bộ |


---

## Giai đoạn 5 – Inpainting (2026-10-29, sau khi bạn duyệt “Start phase 5”)

**Mô hình:** LaMa big-lama (Apache-2.0, TorchScript từ bản phát hành GitHub của IOPaint `Sanster/models`), 196 MB,
SHA-256 `344c77bbcb158f17dd143070d1e789f38a66c04202311ae3a258ef66667a9ea9`, đặt trong
`~/Library/Application Support/LoopStyleLearning/models/`. Chạy bằng torch 2.14 có sẵn trên **MPS** (lỗi thì tự về CPU).
Không cài/nâng cấp thư viện nào.

| Tính năng | Cách làm | AI / truyền thống |
|---|---|---|
| Cọ xoá vật thừa | Tô trên ảnh bên phải (tab ④ → “Xoá vật thừa (cọ)” → Bật cọ); nét cọ lưu trong tham số → Undo/Redo, lưu phiên, xuất cả bộ đều dùng được | LaMa cho vùng lớn, Telea cho vùng mảnh (tự chọn) |
| Sửa nền khi thon người | Biến dạng chỉ áp lên người; nền trong vùng tác động lấy từ “tấm nền sạch” (LaMa xoá toàn bộ người) → cột/cửa không còn bị cong | Pose mask + LaMa |
| Xoá tóc con bay ra nền | Mặt nạ tóc (Selfie Multiclass) + top-hat/black-hat tìm sợi mảnh ngoài khối tóc, trên nền → Telea | Segmenter (AI) + truyền thống |
| Làm phẳng nếp nhăn trang phục / phông | Giảm dải tần trung (nếp nhăn), bảo vệ cạnh sắc và **vải có hoa văn (ren, thêu, kim sa)**; tối đa 75% | Segmenter (AI) + truyền thống |

**Đã xác minh:** 110/110 test đạt (gồm LaMa thật trên MPS và 2 ảnh thật). LaMa: nạp lần đầu 4 s, mỗi lần lấp 0,37 s
(vùng 1600×1100), RAM tiến trình ~0,8 GB. Xoá nhẫn trên tay trong ảnh chân dung thật: sạch, không lộ vệt.
Thon eo có sửa nền: nền ngoài người giữ nguyên tuyệt đối (test tổng hợp có cột thẳng). 24 MP: cọ + tóc + vải xuất 7,6 s;
thon eo + LaMa xuất 3,4 s; RAM đỉnh ≤ 4,6 GB (gồm cả ảnh phóng to dùng để đo).

**Lỗi tìm thấy & đã sửa:** `cv2.inpaint` với float32 cho kết quả sai trên OpenCV 5 (→ dùng 16-bit từng kênh);
tấm nền sạch chỉ xoá dải eo nên màu áo lan vào nền (→ xoá toàn bộ người); làm phẳng nếp nhăn xoá luôn hoa văn ren áo dài
(→ bảo vệ vải có hoa văn, giới hạn 75%); dò tóc con trên ảnh 24 MP mất 57 s (→ dò ở ≤ 2048 px, còn < 1 s).

**Chưa xác minh / giới hạn:**
- Tóc con tối trên nền tối/nhiều chi tiết (cây, hoa) thường KHÔNG được phát hiện; sợi tóc vắt ngang mặt không xử lý.
  Hiệu quả nhất với phông studio sáng/trơn.
- Làm phẳng vải ở mức cao làm mất khối nếp gấp tự nhiên (tay áo); vải ren/thêu được giữ nên hiệu quả chủ yếu với satin,
  lụa, voan, phông. Chưa thử trên váy cưới satin thật.
- LaMa lấp vùng lớn (> ~25% ảnh) hoặc vùng có cấu trúc phức tạp (chữ, hoa văn lặp) có thể sai; kết quả phóng từ ≤ 1024 px
  nên vùng lấp mềm hơn xung quanh (đã thêm hạt nhiễu cùng mức để bù).
- Sửa nền khi thon người phụ thuộc chất lượng mặt nạ người của Pose: tóc xoã, voan mỏng có thể bị cắt viền.
- Chưa thử RAW, ảnh nhóm đông người, váy cưới xoè rộng thật.

**Tiếp theo đề xuất:** GĐ6 – plugin GFPGAN (venv riêng) cho mặt nhỏ/mờ, kiểm tra nhận dạng bằng SFace; preset retouch
lưu thành hồ sơ và áp cả bộ. Tiêu chí: SFace trước/sau ≥ ngưỡng, thiếu plugin không crash, preset cho kết quả nhất quán.
