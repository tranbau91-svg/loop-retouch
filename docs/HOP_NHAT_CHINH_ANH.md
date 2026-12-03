# Hợp nhất “Loop AI Style Learning / Retouch” vào phần mềm chỉnh ảnh `chinh_anh.py` – Phân tích & kế hoạch

Ngày 2026-10-30. Chỉ đọc và chạy thử (kết quả ở thư mục tạm), **chưa sửa file nào** trong `/Volumes/SAMSUNG DO/2 CONG CU SU KIEN/IN LAY LIEN`.

## 1. Hai phần mềm hiện có

| | `chinh_anh.py` (phần mềm chỉnh ảnh cũ) | Loop AI Style Learning / Retouch (mới) |
|---|---|---|
| Vị trí | `/Volumes/SAMSUNG DO/2 CONG CU SU KIEN/IN LAY LIEN/chinh_anh.py` – 1 file, 3.289 dòng, **không có git** | `/Volumes/SAMSUNG DO/3 PHAN MEM/31 ANH/CHINH ANH AI` – package `loop_style`, git, 110 test |
| Giao diện | Trình duyệt (máy chủ HTTP `localhost:8765` + HTML/JS trong file), 9 tab | PySide6 (cửa sổ Mac), 4 tab |
| Môi trường | `~/.loop-claude/venv`: Python 3.13, OpenCV 4.14, mediapipe, rawpy, **onnxruntime**, Apple Vision; không có torch/PySide6 | `~/.venvs/loop-ai-culling`: Python 3.12, OpenCV 5.0, PySide6, torch (dùng chung với Loop AI Culling) |
| Ai đang dùng | **Dây chuyền chạy tiệc**: `chon_anh_tu_dong.py` import `chinh_anh` → chỉnh theo cài sẵn `_IN_TU_DONG` → in DNP + gửi khách. Cài sẵn này đang bật kéo chân, thon người, xoá nhăn áo, làm nét… | Chỉ dùng thủ công |

⚠ **Rủi ro lớn nhất:** sửa `chinh_anh.py` có thể làm đổi ảnh in tự động ngay trong tiệc. Mọi thay đổi phải giữ **y hệt kết quả**
của các cài sẵn đang có (kiểm bằng so sánh pixel trước/sau trên bộ ảnh mẫu).

## 2. Bảng chức năng – có / chưa / bên nào tốt hơn

Cột “Đánh giá” dựa trên đọc code + chạy thử cùng 2 ảnh áo dài thật (chân dung ¾ và toàn thân).

| Nhóm | `chinh_anh.py` | Mới | Đánh giá |
|---|---|---|---|
| Màu cơ bản (nhiệt độ K, tint, phơi sáng, tương phản, sáng/tối, trắng/đen) | Có | Có | Cũ đầy đủ hơn (nhiệt độ theo Kelvin, độ chói, chế độ Tự động) |
| Kết cấu, độ rõ, khử sương, độ tươi | Có | Chỉ vibrance | **Cũ hơn** |
| Levels, Đường cong (tay), Bánh xe phân loại màu, Màu chọn lọc, Hiệu chỉnh màu (calibration) | Có | Không | **Cũ hơn** |
| HSL 8 màu | Có | Có | Tương đương |
| LUT `.cube` | Đọc/ghi | Đọc | Cũ hơn (ghi được) |
| **Học màu từ cặp ảnh** (gốc + đã chỉnh cùng tấm, SIFT căn khớp → LUT 3D + bù tối góc + độ nét) | Có | Không | **Cũ có, mới không** – học chính xác 1 phép chỉnh |
| **Học phong cách từ nhiều ảnh mẫu** (không cần ảnh gốc, tổng hợp robust, độ tin cậy, theo điều kiện ánh sáng, áp thích ứng từng ảnh) | Không | Có | **Mới có, cũ không** – hai cách học bổ sung cho nhau |
| Chi tiết: khử nhiễu giữ cạnh, khử nhiễu màu, làm nét có mặt nạ, nhiễu hạt, méo ống kính, tối góc | Có | Không | **Cũ hơn** |
| Cắt & xoay (gợi ý thẳng) | Có | Không | Cũ hơn |
| Da mặt (mụn, mịn, giữ vân, đồng bộ tông, sáng/hồng, dầu, quầng thâm, bọng mắt, tạo khối) | Có, nhiều mục hơn | Có (mịn 2 thang, mụn, đều màu, thâm, dầu, sáng) | Thử cùng mức 70: **cũ mịn mạnh kiểu Evoto nhưng mất vân da, da hơi “sáp”**; mới giữ lỗ chân lông, tự nhiên hơn nhưng nhẹ tay. Cũ nhiều mục hơn (tạo khối, bọng mắt, hồng da) |
| Da toàn thân, tóc mượt/đậm, che chân tóc thưa | Có | Da toàn thân | Cũ nhiều hơn |
| Tóc con bay ra nền | Không | Có | Mới |
| Mắt/răng/môi | Nhiều mục (mi, tròng đen, viền môi…) | 4 mục | Cũ nhiều hơn |
| Dáng mặt (thon, V-line, cằm, mắt, mũi, miệng) | Có | Có (+ chống gập ảnh) | Cũ mạnh tay & nhiều mục hơn; mới có kiểm tra chống gập/méo |
| Thon người, kéo chân | Có | Có + bảo vệ đường thẳng/người bên cạnh, **sửa nền bằng LaMa**, từ chối kéo chân khi không thấy bàn chân | **Mới an toàn hơn** (ảnh toàn thân thử: cũ không đổi gì do không tìm được dáng, mới thon được) |
| Xoá nhăn quần áo | Có (giữ váy trắng) | Có (giữ ren/thêu) | Tương đương, mỗi bên một kiểu bảo vệ |
| Xoá vật thừa bằng cọ (inpainting AI) | Không | Có (LaMa) | **Mới** |
| Phục hồi mặt AI (GFPGAN) | Có (ONNX) | Không | **Cũ** |
| Nhận diện người (cô dâu, chú rể, bố mẹ) + thông số riêng từng người | Có | Không | **Cũ** |
| Máy in & ICC, xem thử bản in, xuất TIFF in + JPEG khách | Có | Không | **Cũ** (cốt lõi dây chuyền in) |
| Kiểm tra chất lượng trước/sau + tự sửa lỗi | Có | Không | **Cũ** |
| Cài sẵn (preset) | Có (JSON) | Hồ sơ phong cách (SQLite) | Cũ dùng cho in tự động |
| **Hoàn tác / Làm lại**, lịch sử, tự lưu phiên chỉnh từng ảnh | **Không có** | Có | **Mới** |
| Xuất cả bộ cùng thiết lập, giữ 16-bit/EXIF/orientation, xoá GPS, không ghi đè gốc | Một phần | Có | Mới chặt chẽ hơn |
| Kiểm thử tự động | Không | 110 test | Mới |

**Kết luận:** `chinh_anh.py` là phần mềm chính đầy đủ hơn hẳn về màu, chi tiết, in ấn, nhận diện người và đang chạy
sản xuất → làm **phần mềm chủ**. Phần mới đóng góp: học phong cách từ nhiều ảnh, hoàn tác/lịch sử, cọ xoá vật thừa (LaMa),
sửa nền khi thon người, tóc con, các cơ chế an toàn (chống gập, đường thẳng, bàn chân), xuất ảnh chặt chẽ và bộ test.

## 3. Kế hoạch đề xuất

**Nguyên tắc:** không tạo app thứ hai; `chinh_anh.py` là app chủ (giao diện trình duyệt); app PySide6 không xoá nhưng
không phát triển tiếp; **cài sẵn hiện có cho ra ảnh y hệt** (tham số mới mặc định tắt).

| Bước | Nội dung | Nghiệm thu |
|---|---|---|
| 0 | Git + bản zip cho `/Volumes/SAMSUNG DO/2 CONG CU SU KIEN/IN LAY LIEN`; bộ ảnh mẫu + “ảnh chuẩn” của mọi cài sẵn (`_IN_TU_DONG`, `Dai Hy 2`, `MAU`, `KHONG AP DUNG`) để so sau mỗi bước | Có thể quay lại bất kỳ lúc nào |
| 1 | `loop_style` chạy được trong `~/.loop-claude/venv` (Python 3.13, OpenCV 4.14) | Toàn bộ test lõi đạt trong venv đó |
| 2 | Tab **Học màu** chia 2 mục: “Học từ cặp ảnh (gốc + đã chỉnh)” (giữ nguyên) và **“Học phong cách từ nhiều ảnh mẫu”** (hồ sơ, thêm ảnh, phân tích, bảng đặc trưng, độ tin cậy, chọn hồ sơ + cường độ). Tham số `phong_cach` nằm trong cài sẵn → **dùng được cho in tự động** | Cài sẵn cũ: ảnh ra trùng pixel; chọn hồ sơ: ảnh đổi đúng hướng |
| 3 | Hoàn tác / Làm lại (Ctrl+Z / Ctrl+Shift+Z) + lịch sử trong giao diện web; tự lưu phiên chỉnh theo ảnh | Test giao diện + thao tác tay |
| 4 | Chuyển sang: cọ xoá vật thừa (LaMa bản **ONNX** chạy bằng onnxruntime có sẵn – cần tải ~200 MB), sửa nền khi thon người, tóc con, bảo vệ đường thẳng/bàn chân, xoá GPS khi xuất | Test + kiểm tra trực quan |
| 5 | Gộp tính năng trùng: giữ bản tốt hơn, thêm lựa chọn “Tự nhiên (giữ vân da)” cho Mịn da, thêm chống gập cho dáng mặt cũ | So sánh trước/sau trên ảnh thật |
| 6 | Bộ test cho `chinh_anh.py` + báo cáo | Báo cáo kết quả thật |
