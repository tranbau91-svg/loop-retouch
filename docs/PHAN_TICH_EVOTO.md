# Phân tích giao diện & chức năng Evoto (từ ảnh chụp màn hình 30/10/2026) → áp dụng cho Loop Retouch

Mục tiêu: học **cách bố trí và luồng làm việc** của Evoto cho phần mềm riêng của Loop (không sao chép thương hiệu,
biểu tượng hay mô hình của Evoto). Logo tạm bỏ, ưu tiên chức năng.

## 1. Bố cục màn hình

| Vùng | Evoto có gì | Ý nghĩa với quy trình |
|---|---|---|
| **Thanh trên – trái** | Nhập ảnh (+), Tìm kiếm, Hoàn tác (có mũi tên mở lịch sử), công cụ Tay (kéo ảnh), **cọ chữa** (Free), **cọ xoá**, tẩy, nút **AI Lab** | Công cụ thao tác trực tiếp trên ảnh luôn trong tầm tay |
| **Thanh trên – giữa** | Hai chế độ: **Thư viện ảnh** / **Tinh chỉnh** | Thư viện = duyệt, lọc, chấm sao cả bộ; Tinh chỉnh = sửa từng tấm |
| **Thanh trên – phải** | Nút **Xuất** nổi bật (màu nhấn), so sánh, đồng bộ đám mây, thông báo, tài khoản | Xuất là hành động chính |
| **Cột trái** | Dải biểu tượng nhỏ: **Cài sẵn**, (kết cấu/khác), **Lịch sử**. Bảng **Cài sẵn**: tab *Đề xuất / Của tôi*, bộ lọc, chip *Cá nhân · Yêu thích · Đã mua · Gần đây*, **thư mục** cài sẵn (vd. “IN LAY LIEN”) chứa danh sách cài sẵn; thời gian cập nhật, làm mới | Áp cài sẵn chỉ bằng 1 lần bấm, tổ chức theo thư mục từng show |
| **Giữa** | Ảnh lớn; góc dưới trái ghi cỡ xem trước (2048 px, watermark); nút so sánh góc dưới phải ảnh | Ảnh chiếm tối đa diện tích |
| **Dưới ảnh – thanh lọc** | Lọc theo **sao**, **nhãn màu**, **cờ**, Nhóm, Thời gian chụp, Loại phiên bản, **Trạng thái chỉnh sửa**, **Trạng thái xuất**, Định dạng, Hướng ảnh, Tên | Lọc nhanh 1.000+ ảnh của một tiệc |
| **Dưới ảnh – thanh trạng thái** | Lọc/sắp xếp, “1420 ảnh / Đã chọn 1”, tên file, chấm sao/cờ ảnh đang xem, **Phù hợp · 1:1 · 34%**, màu nền xem ảnh, **B\|A** (trước/sau) | Thông tin & phóng to luôn hiển thị |
| **Dải ảnh** | Thumbnail có nhãn RAW, số thứ tự, khung chọn màu nhấn | Chuyển ảnh liên tục, chọn nhiều để đồng bộ |
| **Cột phải – bảng** | Tiêu đề nhóm (vd. **Chỉnh sửa chân dung**) + nút chọn mặt / đặt lại; **chip đối tượng**: Nữ, Nam, Trẻ con, Nữ lớn tuổi, Nam lớn tuổi, Đơn, Tất cả; **Thanh trượt tổng** (100); các mục **gập/mở** (Xoá khuyết điểm, Tinh chỉnh khuôn mặt…); thanh trượt có **mũi tên mở thanh con** (vd. Xoá tàn nhang & mụn → Xoá tàn nhang, Xoá mụn); công tắc bật/tắt (Xoá nốt ruồi); biểu tượng ⓘ giải thích | Chỉnh theo từng nhóm người, một thanh tổng để giảm/tăng cả nhóm |
| **Cột phải – chân** | **Lưu cài sẵn mới**, **Đồng bộ** (áp thiết lập cho ảnh đã chọn), cài đặt | Làm 1 tấm rồi đồng bộ cả bộ |
| **Dải biểu tượng phải ngoài cùng** | Nhóm công cụ: AI, Màu, Kết cấu, **Chân dung**, Nền/Hoạ tiết, **Trang phục**, Thú cưng, Cắt/Biến đổi, Hiệu ứng, Máy ảnh/Ống kính, Thư mục/Xuất, Yêu thích | Mỗi biểu tượng mở một bảng điều chỉnh |
| Màu sắc | Nền xám than, chữ trắng, **màu nhấn vàng** cho Xuất & chọn | Loop dùng màu kem thương hiệu thay cho vàng |

## 2. Chức năng của Evoto ↔ Loop Retouch

| Chức năng Evoto | Loop hiện có? (chinh_anh + engine mới) | Ghi chú / việc cần làm |
|---|---|---|
| Thư viện ảnh: lưới, lọc sao/cờ/nhãn màu/trạng thái | Một phần (chọn ảnh tự động có điểm, nhóm) | **Cần làm**: chế độ Thư viện, chấm sao/cờ/nhãn, lọc |
| Dải ảnh + chọn nhiều + Đồng bộ | Engine mới có “xuất cả bộ cùng thiết lập” | **Cần làm**: dải ảnh, chọn nhiều, Đồng bộ |
| Cài sẵn theo thư mục, yêu thích, gần đây | Có cài sẵn JSON (`CAI SAN`), có ★ in tự động | **Cần làm**: thư mục, yêu thích, gần đây, đề xuất |
| Lịch sử + hoàn tác có danh sách | Engine mới có lịch sử | Đưa lên giao diện (mũi tên cạnh Hoàn tác + bảng Lịch sử) |
| Cọ chữa / cọ xoá / tẩy | Engine mới có cọ xoá (LaMa) | **Cần thêm**: cọ chữa nhanh (Telea), tẩy nét cọ |
| AI Lab / Tự động | chinh_anh có chế độ “Tự động” màu | Nút ✦ Tự động cho từng nhóm |
| Chip đối tượng (Nữ/Nam/Trẻ em/Lớn tuổi) | chinh_anh nhận diện **vai** (cô dâu, chú rể, bố mẹ) + thông số riêng | Dùng chip theo vai; **giới tính/tuổi cần mô hình phân loại** (chưa có) |
| Thanh trượt tổng cho nhóm | Chưa | **Cần làm**: nhân hệ số cho cả nhóm |
| Thanh trượt có thanh con | Chưa | Ví dụ: Xoá mụn & đốm → Mụn, Đốm |
| Xoá mụn, tàn nhang, nốt ruồi | Có mụn/đốm; nốt ruồi chưa (cố ý giữ) | Thêm công tắc “Xoá nốt ruồi” (cho phép xoá đốm lớn hơn) |
| Giảm bóng khuôn mặt, quầng thâm, bọng mắt | Có cả 3 | — |
| Phản quang mắt kính | Chưa | Cần mô hình riêng – để sau |
| Làm sạch lỗ mũi, nếp nhăn môi, râu đổ bóng, nọng cằm | Chưa | Một phần làm được bằng mặt nạ landmark + làm mịn/lấp; nọng cằm cần biến dạng – để sau |
| Màu sắc, HSL, đường cong, phân loại màu, LUT | Có (chinh_anh đầy đủ) | — |
| Học màu | Có: từ cặp ảnh (cũ) + từ nhiều ảnh mẫu (mới) | Hơn Evoto ở phần học từ nhiều ảnh, có độ tin cậy |
| Dáng người, kéo chân | Có (mới có sửa nền LaMa) | — |
| Trang phục: xoá nhăn | Có | — |
| Nền: xoá vật, mở rộng nền | Xoá vật có; mở rộng nền chưa | Mở rộng nền = outpainting – để sau |
| Cắt/xoay, ống kính | Có | — |
| Xuất: định dạng, chất lượng, watermark | Có TIFF in + JPEG khách, ICC | Thêm watermark & cài đặt xuất |
| Máy in / in tự động | **Có (Evoto không có)** | Giữ – lợi thế riêng của Loop |
| Thú cưng, Đám mây, Tài khoản/mua | Không | Không cần |

## 3. Thứ tự ưu tiên khi làm thật

1. Khung giao diện kiểu Evoto + chế độ **Tinh chỉnh** chạy được với toàn bộ chức năng hiện có (chinh_anh + engine mới),
   Hoàn tác/Lịch sử, Trước/Sau, phóng 1:1.
2. **Dải ảnh + chọn nhiều + Đồng bộ + Xuất cả bộ**.
3. **Cài sẵn** theo thư mục / yêu thích / gần đây, nút Lưu cài sẵn mới; giữ ★ in tự động.
4. Chip đối tượng theo vai + **thanh trượt tổng**, thanh trượt có thanh con.
5. Chế độ **Thư viện**: lưới, sao, cờ, nhãn màu, lọc trạng thái chỉnh sửa/xuất.
6. Bổ sung chức năng còn thiếu (cọ chữa, xoá nốt ruồi, nếp nhăn môi, lỗ mũi, nọng cằm, watermark).
