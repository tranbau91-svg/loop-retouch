# Kiểm tra phối hợp chức năng – Loop Retouch (30/10/2026)

## Thứ tự xử lý (trên → dưới)
1. Xoá thông minh (LaMa) – trên ảnh gốc, trước mọi chỉnh sửa
2. Khử nhiễu viền (lõi)
3. Màu & sáng tổng thể (lõi: mẫu màu .cube, cân trắng, tông, HSL, phân loại màu…) → **mặt nạ cục bộ** áp tiếp lên kết quả
4. AI phục hồi mặt (GFPGAN, khi bật) → da & mặt (lõi) → tóc, da thân (lõi) → **da kiểu Evoto** (màu da từng người, đồng bộ nhiều người, kết cấu)
5. Che chân tóc, xoá nhăn áo, tạo hình mặt (lõi)
6. Dáng: kéo chân / thon kiểu cũ (lõi) → **dáng toàn thân theo khớp xương**
7. Chi tiết, khử nhiễu, sắc nét, méo ống kính (lõi)
8. Góc xoay / phóng / dịch (lõi) → **xoay 90°, lật, khung cắt**
9. Phong cách đã học (khi chọn)

## Chồng chéo / mâu thuẫn tìm thấy và cách xử lý
| Vấn đề | Hậu quả | Đã xử lý |
|---|---|---|
| Cọ mặt nạ, cọ xoá, vùng đỏ, ống hút, ô khuôn mặt tính theo ảnh gốc nhưng khung xem có thể đã cắt / xoay / lật / uốn dáng | Nét tô lệch chỗ | Khi tô / bấm lên ảnh (cọ, xoá, ống hút, bảng Mặt nạ đang chọn mặt nạ, Nhận diện) khung xem tạm hiện ảnh **chưa** cắt-xoay-uốn |
| Mẫu màu (.cube) độ mạnh > 100% | Vài điểm ảnh hỏng (NaN) | Chặn giá trị âm sau bảng màu (≤ 100% y hệt cũ) |
| Đồng bộ sao chép nét xoá, mặt nạ từng người / cọ tô sang ảnh khác | Xoá / chỉnh sai vị trí ở ảnh khác | Đồng bộ chỉ mang mặt nạ chung (Người, Phông nền) |
| Cài sẵn lưu cả nét xoá / mặt nạ của ảnh lúc lưu | Áp cài sẵn mang vết xoá lạ sang ảnh khác | Nét xoá & mặt nạ luôn của riêng từng ảnh; cài sẵn không đè khung cắt |
| "Đồng bộ tông da" (cũ) và "AI đồng bộ màu da nhiều người" (mới) | Bật cả hai = chỉnh màu da 2 lần | Thanh cũ chuyển vào mục "Kiểu cũ" kèm cảnh báo |
| "Giảm bóng dầu" và "Độ bóng" (âm) | Cùng giảm bóng | Giữ cả hai (khác vùng: trán-mũi-cằm / toàn da), đổi tên cho rõ |
| "Kéo chân", "Thon người" (cũ) và "Chiều cao", "Làm thon" (mới) | Bật cả hai = kéo / thon 2 lần | Thanh cũ ở mục "Kéo chân & thon (kiểu cũ)" |
| "Phóng & dịch khung" (cũ) và khung cắt mới | Cùng cắt | Thanh cũ ở mục kiểu cũ; dùng chung được (phóng trước, cắt sau) |
| Tự động kiểu cũ (che_do) và nút Tự động mới | — | Nút mới tự chuyển kiểu cũ thành thông số |

## Kết quả chạy thử
- 120 tổ hợp ngẫu nhiên nhiều chức năng trên ảnh cưới 17 người: **0 lỗi**, 0 cảnh báo số học (sau khi sửa), đúng kích thước; trung bình 0,9 s / lần dựng (1800 px), chậm nhất 3,5 s.
- Xuất 6 ảnh cỡ gốc (24 MP) bật mọi chức năng, **song song** 34 lần dựng xem trước: 0 lỗi, file đúng 13×18 cm 300 ppi.
- Kiểm thử tự động 36/36; hồi quy cài sẵn 6/6 qua lõi và qua toàn bộ phần mở rộng.
- Chạy lại: `python loop_retouch/tests/thu_phoi_hop.py 120`
