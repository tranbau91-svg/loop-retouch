# Loop AI Style Learning

Học phong cách chỉnh màu từ ảnh mẫu đã chỉnh đẹp, lưu thành **hồ sơ phong cách** trên máy và áp dụng cho ảnh mới
của Loop Production. Chạy hoàn toàn offline – ảnh khách hàng không rời khỏi máy. **Không bao giờ ghi đè ảnh gốc.**

> Thư mục này ban đầu trống: không có mã nguồn photo editor nào để tích hợp vào. Module được xây dựng theo đúng
> quy ước của các phần mềm Loop hiện có (Loop AI Culling / Loop Film): PySide6, giao diện tối, venv
> `~/.venvs/loop-ai-culling`, đọc RAW bằng rawpy, mô hình khuôn mặt YuNet. Các dự án đó **không bị sửa**;
> module chỉ đọc file mô hình YuNet đã tải sẵn của Loop AI Culling. Khi có editor chính, gọi
> `loop_style.ui.style_window.open_style_learning(parent)` để mở mục "AI Style Learning".

## 1. Cài đặt

Máy đã có môi trường của Loop AI Culling thì không cần cài thêm gì. Kiểm tra:

```bash
cd "/Volumes/SAMSUNG DO/PHAN MEM/Claude/AI Style Learning"
```

```bash
zsh setup_env.sh
```

Chạy giao diện:

```bash
./run.sh
```

Thư viện: PySide6, numpy, Pillow, opencv-contrib-python (bắt buộc); rawpy (tuỳ chọn, đọc RAW); pytest (kiểm thử).

## 2. Hướng dẫn sử dụng

1. **Tạo hồ sơ**: cột trái → “＋ Tạo hồ sơ mới” → đặt tên, ví dụ `Loop Wedding Natural`, `Loop Film Warm`,
   `Loop Skin Clean`, `Loop Outdoor Green`, `Loop Indoor Tungsten`.
2. **Thêm ảnh mẫu** (tab ① Ảnh mẫu): “Thêm ảnh mẫu…” (chọn nhiều file) hoặc “Thêm thư mục…”. Hỗ trợ JPEG/JPG,
   PNG, TIFF (8 và 16-bit) và RAW. Ảnh trùng nội dung, ảnh lỗi, file không phải ảnh được báo riêng và bỏ qua.
   Nên dùng **10–30 ảnh thành phẩm cùng một phong cách**, nhiều cảnh khác nhau.
3. **“Phân tích và cập nhật phong cách”**: trích xuất đặc trưng từng ảnh rồi tổng hợp. Lần sau chỉ ảnh mới/đã đổi
   được phân tích lại; “Phân tích lại toàn bộ” để làm lại hết.
4. **Xem kết quả** (tab ② Đặc trưng đã học): độ tin cậy, cảnh báo (ảnh lệch phong cách, trộn điều kiện ánh sáng,
   thiếu khuôn mặt…), bảng đặc trưng trung vị và khoảng p25–p75, màu chủ đạo, thông số mục tiêu.
5. **Dọn mẫu**: chọn ảnh trong lưới → “Loại khỏi phân tích” (giữ lại, không dùng) / “Dùng lại” / “Xoá khỏi hồ sơ”
   (file gốc không bị xoá). Hồ sơ được tổng hợp lại ngay. Ảnh bị di chuyển → “Tìm ảnh bị di chuyển…”.
6. **Áp dụng** (tab ③): “Mở ảnh cần chỉnh…” (chọn một hoặc cả bộ) → chọn hồ sơ → “Áp dụng phong cách”.
   - Thanh **Cường độ** 0–100%; bật/tắt từng **nhóm điều chỉnh**; tinh chỉnh Sáng / Ấm-lạnh / Hồng-xanh / Bão hoà.
   - So sánh **Chia đôi** (kéo thanh trắng), **Cạnh nhau**, **Trước**, **Sau**.
   - **Hoàn tác / Làm lại / Về ảnh gốc**. Khung dưới liệt kê đúng các thông số engine đã áp dụng cho ảnh này.
   - **Xuất ảnh này…** (độ phân giải gốc) hoặc **Xuất cả bộ…** (tên file mới, không ghi đè).
   - “Lưu thiết lập này vào hồ sơ” ghi lại cường độ/nhóm/tinh chỉnh thành thiết lập đã xác nhận.
7. **Sao lưu / khôi phục**: nút “⋯” dưới danh sách hồ sơ → file `.loopstyle` (zip: đặc trưng + đường dẫn ảnh mẫu
   + thumbnail nhỏ, không chứa ảnh gốc).

Dòng lệnh (tự động hoá / xử lý hàng loạt):

```bash
./run.sh create "Loop Film Warm"
./run.sh add "Loop Film Warm" ~/Pictures/mau_film_warm/
./run.sh analyze "Loop Film Warm"
./run.sh show "Loop Film Warm"
./run.sh apply "Loop Film Warm" ~/Pictures/album_moi/ --out ~/Pictures/album_moi_film --strength 80
./run.sh backup ~/Desktop/loop_styles.loopstyle
```

## 2b. Chỉnh sửa / Retouch (tab ④)

1. Tab **④ Chỉnh sửa / Retouch** → “Mở ảnh cần chỉnh…” (một hoặc cả bộ).
2. Mở từng nhóm bên trái và kéo thanh trượt: Dáng cơ thể, Kéo dài chân, Dáng khuôn mặt, Da mặt (+ da toàn thân),
   Mắt·Răng·Môi, Phong cách đã học, LUT `.cube`, Ánh sáng & màu. Khung dưới ảnh ghi đúng những gì đang được áp dụng và
   mọi cảnh báo (không thấy mặt, nền có đường thẳng, đã tự giảm biên độ…).
3. Hoàn tác / Làm lại / Về ảnh gốc bất cứ lúc nào – ảnh gốc không bao giờ bị sửa. Phiên chỉnh tự lưu và tự mở lại.
4. “Xuất ảnh này…” (độ phân giải gốc) hoặc “Xuất cả bộ (cùng thiết lập)…” – mỗi ảnh được phân tích lại (mặt, dáng người)
   nhưng dùng chung thông số. Tuỳ chọn “Xoá vị trí GPS khi xuất”.

5. **Xoá vật thừa (cọ)**: mở nhóm “Xoá vật thừa (cọ)” → tích “Bật cọ” → tô lên ảnh bên phải → vùng tô được lấp bằng
   LaMa (AI) hoặc Telea. “Bỏ nét cuối” / “Xoá hết nét” / Hoàn tác đều dùng được.
6. **Tóc con / tóc bay**, **Vải & phông nền** (làm phẳng nếp nhăn – giữ ren/thêu), và tuỳ chọn **Sửa nền bằng AI** khi
   thon người (nền quanh người không bị cong).

Các nhóm biến dạng (dáng mặt, dáng cơ thể, kéo chân) mặc định tắt và bị giới hạn biên độ. Chi tiết, giới hạn và kết
quả kiểm thử: [docs/RETOUCH_REPORT.md](docs/RETOUCH_REPORT.md).

Mô hình AI dùng cho Retouch (offline): YuNet + Face Landmarker (dùng chung với Loop AI Culling), Pose Landmarker heavy,
Selfie Multiclass và LaMa big-lama (trong `~/Library/Application Support/LoopStyleLearning/models/`; LaMa chạy trên MPS).

## 3. Cơ chế học phong cách (đúng như đang chạy)

| Lớp | Là gì | Lưu ở đâu |
|---|---|---|
| Reference image | Ảnh mẫu người dùng cung cấp | Chỉ lưu **đường dẫn** + dấu vân tay nội dung (SHA-1 phần đầu/cuối file) + thumbnail 256px |
| Extracted style features | Số đo trích từ pixel từng ảnh mẫu (bên dưới) | `samples.data` (JSON) trong SQLite |
| Editable parameters | Mục tiêu tổng hợp (trung vị) + thiết lập người dùng xác nhận; engine biến thành **kế hoạch chỉnh** cụ thể cho từng ảnh | `profiles.data` |
| Learned model | Mô hình học sâu đã huấn luyện | **Không có** – trường `learned_model` luôn `None` |

**StyleAnalyzer** (`loop_style/analyzer.py`) – chuẩn hoá cạnh dài 1024px, đo trên ảnh thật:
- Màu: trung bình/độ lệch RGB, bão hoà HSV, Lab trung bình, chroma, colorfulness Hasler–Süsstrunk, histogram hue,
  5 màu chủ đạo (k-means Lab), **color grading** a*/b* của vùng tối/trung/sáng (chỉ đo trên tông gần trung tính,
  loại da/lá/trời để màu vật thể không bị hiểu nhầm là grading), ám màu vùng trung tính.
- Ánh sáng: percentile L* (1…99), độ sáng, tương phản, dải động, cháy sáng/bệt đen, tương phản cục bộ, histogram L*.
- Da: phát hiện mặt bằng **YuNet** → học phân bố màu da từ chính khuôn mặt (Mahalanobis trên a*b*L*) giao với luật
  YCrCb; đo L*/a*/b*/hue da, độ đồng đều, độ chi tiết bề mặt. Không có mặt → chỉ luật màu, đánh dấu “không chắc chắn”.
  **Khuyết điểm da không được đánh giá** (cần mô hình chuyên dụng, hiện không có) – ghi `null`, không bịa số.
- Vùng: xanh lá, bầu trời, vùng trắng/váy cưới (tỉ lệ, L*, a*, b*, hue, chroma, tỉ lệ cháy).
- Độ nét: phương sai Laplacian, nhiễu (Immerkær), tương phản vi mô.
- Điều kiện chụp: vector [key, dải động, tỉ lệ lá, tỉ lệ trời, độ ấm, độ đậm màu] + nhãn (ngoài trời, low-key,
  tungsten…) + ISO/flash từ EXIF (không lưu GPS, serial, tên chủ máy).

**Tổng hợp hồ sơ** (`loop_style/profile.py`): trung vị và p25/p75 cho mọi chỉ số; phát hiện ảnh ngoại lệ bằng
robust z-score (MAD); gom cụm điều kiện chụp để cảnh báo trộn phong cách; độ tin cậy theo số ảnh + độ phân tán +
trộn điều kiện (`<3` ảnh: “rất thấp”, `3–5`: “thấp”, `6–11`: “trung bình”, `≥12`: “cao”).

**StyleTransferEngine** (`loop_style/engine.py`):
1. Đọc ảnh đúng orientation (EXIF), chuyển ICC khác (Adobe RGB…) về sRGB; phân tích ảnh mới bằng cùng StyleAnalyzer.
2. Tính trọng số từng ảnh mẫu theo **khoảng cách điều kiện chụp** với ảnh mới (ảnh tungsten ưu tiên mẫu tungsten);
   tổng hợp lại mục tiêu bằng trung vị có trọng số.
3. Lập **kế hoạch chỉnh** = độ lệch giữa ảnh mới và mục tiêu × hệ số giảm chấn (0.85, giảm thêm khi độ tin cậy thấp),
   **kẹp trong giới hạn an toàn**: đường cong L* đơn điệu (PCHIP), cân bằng trắng a*/b*, split-toning theo vùng,
   vibrance, xoay hue lá/trời, chỉnh da (giới hạn làm sáng da tối đa +4 L*, giữ hue da trong 25°–70°), giữ vùng
   trắng gần trung tính, clarity.
4. Render trong Lab ở **độ phân giải gốc** (ảnh lớn render theo dải để tiết kiệm RAM), bước cuối **bảo vệ gamut**:
   pixel chưa cháy/bệt ở ảnh gốc thì không bị cháy/bệt sau khi chỉnh.
5. Trộn theo cường độ; 0% trả lại đúng mảng ảnh gốc. Không có phép biến đổi hình học → không đổi khuôn mặt, cơ thể,
   bố cục; không crop.

### Phần nào là AI, phần nào là xử lý ảnh truyền thống

| Thành phần | Loại |
|---|---|
| Phát hiện khuôn mặt (YuNet ONNX, OpenCV DNN) – fallback Haar cascade | Mô hình AI có sẵn (không huấn luyện thêm) |
| Mọi đặc trưng màu/sáng/da/độ nét, tổng hợp thống kê, so khớp điều kiện | Xử lý ảnh & thống kê truyền thống |
| Mặt nạ da/lá/trời/trắng | Ngưỡng màu Lab/YCrCb (mô hình da ước lượng từ mặt do AI phát hiện) |
| Toàn bộ engine áp dụng | Biến đổi màu truyền thống (đường cong, dịch Lab, xoay hue, unsharp mask) |
| Huấn luyện / fine-tune mô hình | **Không có** |

## 4. Lưu trữ & bảo mật

- Dữ liệu: `~/Library/Application Support/LoopStyleLearning/` (`styles.db` SQLite, `thumbs/`, `logs/`).
  Đổi vị trí bằng biến môi trường `LOOP_STYLE_HOME`.
- Không lưu ảnh lớn vào database; không gửi gì lên Internet.
- Ảnh mẫu bị di chuyển/xoá: đánh dấu “mất file”, đặc trưng đã đo vẫn dùng được; tìm lại bằng tên + dấu vân tay.

## 5. Cấu trúc mã nguồn

```
main.py                    điểm khởi chạy (giao diện + dòng lệnh)
loop_style/config.py       đường dẫn, định dạng, phiên bản thuật toán
loop_style/image_io.py     đọc/ghi ảnh (orientation, ICC, 16-bit, RAW, không ghi đè)
loop_style/regions.py      khuôn mặt, mặt nạ da/lá/trời/trắng, vùng sáng-tối
loop_style/analyzer.py     StyleAnalyzer
loop_style/profile.py      StyleProfile, Sample, tổng hợp robust, độ tin cậy
loop_style/storage.py      SQLite
loop_style/library.py      nghiệp vụ: nhập, phân tích, loại mẫu, sao lưu/khôi phục, tìm lại ảnh
loop_style/engine.py       StyleTransferEngine (+ TraditionalBackend, AdjustmentPlan)
loop_style/describe.py     diễn giải tiếng Việt
loop_style/edit/           phiên chỉnh sửa non-destructive: session, history, ops/ (body, face_shape, cleanup,
                           skin, features, fabric, style, lut, light_color)
loop_style/vision/         face (Face Landmarker), body (Pose, segmentation, LSD), warp (liquify chống gập),
                           inpaint (LaMa / Telea)
loop_style/ui/             giao diện PySide6 (retouch_panel.py = tab ④)
tests/                     pytest (ảnh tổng hợp, chạy offline)
docs/TEST_REPORT.md        báo cáo kiểm thử
```

## 6. Giới hạn hiện tại & hướng nâng cấp

- **Chưa có mô hình học sâu**: engine học *thống kê* phong cách (tông, màu, grading, da, vùng), không học được
  hiệu ứng phức tạp phụ thuộc ngữ cảnh (chỉnh cục bộ bằng brush, dodge & burn có chủ đích, retouch).
- **Học từ ảnh thành phẩm đơn lẻ**: không có cặp ảnh gốc ↔ ảnh đã chỉnh nên engine suy ra chỉnh sửa bằng cách so ảnh
  mới với *phân bố* của ảnh mẫu. Nội dung ảnh khác nhau nhiều (ảnh toàn cây xanh vs ảnh cận mặt) vẫn có thể bị
  hiểu như khác phong cách – đã giảm bằng so khớp điều kiện chụp, đo grading trên tông trung tính và giới hạn an toàn.
- Khuyết điểm da, làm mịn da, khử nhiễu: chưa làm (cần mô hình phù hợp); chỉ đo texture/độ đồng đều da.
- Phân vùng lá/trời/váy dùng ngưỡng màu, có thể nhầm (tường xanh, váy ngà vàng). Mô hình phân vùng ngữ nghĩa sẽ chính
  xác hơn.
- Ảnh 16-bit TIFF/PNG đọc bằng OpenCV: chưa chuyển ICC (giả định sRGB). RAW giải mã bằng rawpy với WB máy ảnh.
- Nhận diện mặt thật bằng YuNet đã được dùng trong Loop AI Culling nhưng **chưa được test tự động ở đây** (không có
  ảnh chân dung công khai trong bộ test); nhánh dùng khuôn mặt được kiểm bằng bbox giả lập.
- Hướng nâng cấp (giữ nguyên kiến trúc): thêm backend mới cạnh `TraditionalBackend` – (1) dự đoán **3D LUT** /
  bilateral grid từ cặp ảnh trước–sau của Loop (khi có dữ liệu cặp), (2) mô hình phân vùng người/váy/trời/cây
  (SegFormer, MediaPipe selfie segmentation), (3) mô hình da/khuyết điểm chuyên dụng; xuất XMP preset cho Lightroom.
