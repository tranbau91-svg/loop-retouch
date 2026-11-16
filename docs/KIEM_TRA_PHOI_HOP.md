# Kiểm tra phối hợp chức năng – Loop Retouch (30/10/2026)

## Thứ tự xử lý (trên → dưới)
1. Xoá thông minh (LaMa) – trên ảnh gốc, trước mọi chỉnh sửa
2. Khử nhiễu viền (lõi)
3. Màu & sáng tổng thể (lõi: mẫu màu .cube, cân trắng, tông, HSL, phân loại màu…) → **mặt nạ cục bộ** áp tiếp lên kết quả
   → **Phông nền** (nen_ai, 16/11/2026: làm sạch nền, thay nền màu trơn, giữ bóng; mặt nạ người Apple Vision tính trên
   ảnh gốc; chỉ chạy trong lần dựng ảnh, không chạy trong Tự động / phối màu)
4. AI phục hồi mặt (GFPGAN, khi bật) → da & mặt (lõi; **Mặt nạ chi tiết** khi bật: phân vùng mặt 19 lớp cắt mặt nạ
   da / răng / môi, cũng dùng cho kẻ mày & son ở Trang điểm) → tóc, da thân (lõi) → **da kiểu Evoto** (màu da từng người, đồng bộ nhiều người, kết cấu)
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

## Nâng cấp 16/11/2026 (tag git `truoc-nang-cap` = trạng thái trước khi sửa)
| Việc | Kết quả đo (MacBook M1 Pro, ảnh cưới 17 người 25 MP) |
|---|---|
| GFPGAN chạy CoreML định dạng MLProgram (GPU / Neural Engine) | dựng 1800 px có phục hồi mặt: 22,3 s → 8,8 s; kết quả mô hình trùng CPU |
| Phân vùng người 4 luồng song song (mỗi luồng một bộ phân vùng) | phân tích khi mở ảnh: 5,1 s → 2,0 s (3,8 s khi có thêm phân vùng mặt chi tiết); mặt nạ y hệt |
| Mặt nạ chi tiết (face-parsing BiSeNet resnet18, `face_parsing_resnet18.onnx`, mặc định tắt) | son / màu môi phủ đúng môi thật; mịn da không lên tóc rủ, kính, mày |
| Phông nền (`nen_ai.py`, mặc định tắt) | dựng 1800 px +0,7 s; xuất 25 MP ~5 s |

Kiểm chứng: cài sẵn và 60 tổ hợp chức năng cho ảnh trùng từng điểm ảnh với bản trước nâng cấp khi các chức năng mới
tắt; kiểm thử 52/52; thử phối hợp 120 tổ hợp (có cả chức năng mới) 0 lỗi; pytest 107 đạt.
Giới hạn: Thay nền hợp với phông trơn. Ảnh sảnh tiệc đông người, mặt nạ Vision có thể sót mảnh nhỏ ở chân / váy.
Mô hình phân vùng mặt huấn luyện trên CelebAMask-HQ (bộ dữ liệu chỉ cho nghiên cứu) – cân nhắc khi dùng thương mại.
