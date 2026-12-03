# Cập nhật mẫu Màu AI từ bên ngoài (liên kết với Claude)

## Nguồn đang dùng (đặt 30/10/2026)
`/Volumes/SAMSUNG DO/4 TAI NGUYEN/MAU MAU/MAU AI` – thư mục trên ổ SAMSUNG DO (có `DOC TRUOC.txt`, `muc_luc.json`).
Loop Retouch tự kiểm tra mỗi ngày khi mở; ổ không cắm thì bỏ qua, phần mềm vẫn chạy với các gói đã cài.

## Cách hoạt động
```
Máy / phiên Claude bên ngoài                       Loop Retouch (máy chỉnh ảnh)
  soạn gói mẫu .json  ──►  NGUỒN dùng chung  ──►  ↻ Kiểm tra cập nhật (hoặc tự kiểm tra mỗi ngày)
  chạy xuat_muc_luc.py      (thư mục / https)        kiểm tra → cài gói mới vào
                                                     ~/Library/Application Support/LoopRetouch/mau_ai
```
- **Nguồn** đặt trong Loop Retouch: *Màu AI → Thư viện phong cách → Đề xuất → ⚙ Nguồn…*
  - *Thư mục*: ổ mạng, NAS, iCloud Drive, Google Drive đồng bộ… (máy bên ngoài ghi vào, máy chỉnh ảnh đọc).
  - *Địa chỉ https*: thư mục web chứa `muc_luc.json` + các gói (GitHub raw, máy chủ studio…).
- Loop Retouch **chỉ** tải gói có `phien_ban` cao hơn gói đang có. Gói cũ bị thay / gỡ được cất vào `mau_ai/_cu/`.
- An toàn: gói chỉ là dữ liệu. Chỉ nhận thông số màu & sáng của thẻ Màu sắc (danh sách: `python cong_cu/xuat_muc_luc.py --khoa`),
  giá trị bị kẹp trong giới hạn thanh trượt; sai sha256, quá 512 KB, sai cấu trúc → bỏ qua và báo lỗi.
  Không nhận: bảng màu .cube, chế độ Tự động kiểu cũ, đường cong điểm, mục học từ ảnh mẫu.
- Không có nguồn / mất mạng / ổ chưa cắm: phần mềm vẫn chạy bình thường với các gói đang có.

## Cấu trúc một gói (`ten_goi.json`, tên file chỉ gồm chữ không dấu, số, `_`, `-`)
```json
{
  "goi": "Xu hướng cưới 2026",
  "phien_ban": "2",
  "nguon": "Claude – phiên soạn mẫu tháng 11/2026",
  "ghi_chu": "Mô tả ngắn gói này",
  "mau": [
    {"id": "film_am", "ten": "Film ấm (kiểu Portra)", "nhom": "Film", "mo_ta": "…",
     "ts": {"nhiet_do_k": 5350, "sac_thai": 3, "tuong_phan": -8, "cg_sang_h": 45, "cg_sang_s": 10}}
  ]
}
```
Giá trị gốc (không đổi) của mọi thanh là 0, riêng `nhiet_do_k` là 5000 (giữ nguyên), `cg_tron` 50. Chỉ ghi thông số cần đổi.

## Xuất bản (trên máy bên ngoài)
```bash
python loop_retouch/cong_cu/xuat_muc_luc.py "<thư mục nguồn>" --ten "Loop Studio – mẫu màu"
```
Lệnh kiểm tra từng gói bằng đúng bộ lọc của Loop Retouch rồi ghi `muc_luc.json` (phiên bản, số mẫu, sha256).

## Câu lệnh mẫu giao cho Claude (trên máy bên ngoài, mở Claude Code tại thư mục dự án này)
> Soạn gói mẫu Màu AI mới cho Loop Retouch theo xu hướng ảnh cưới <mô tả / ảnh tham khảo>, 5–8 mẫu,
> đúng cấu trúc trong docs/CAP_NHAT_MAU_AI.md, chỉ dùng thông số trong `cong_cu/xuat_muc_luc.py --khoa`.
> Lưu vào "<thư mục nguồn>", tăng `phien_ban` nếu sửa gói cũ, rồi chạy xuat_muc_luc.py và báo lỗi nếu có.

Có thể đặt thành **việc định kỳ** của Claude (vd mỗi tháng soạn một gói theo xu hướng mới) – cần anh đồng ý và
chọn nguồn trước, vì việc này chạy tự động và ghi vào nguồn dùng chung.
