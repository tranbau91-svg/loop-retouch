# Loop Retouch – đọc nhanh cho mọi phiên Claude (người dùng nói tiếng Việt, trả lời tiếng Việt)
Phần mềm chỉnh ảnh cưới, chạy trên Mac M1 Pro 16 GB. Code thật: `loop_retouch/`. Python: `~/.venvs/loop-retouch/bin/python`.
Dữ liệu: `~/Library/Application Support/LoopRetouch/`; màu đã học: `loop_retouch/CAI SAN/_hoc_anh/`; nhật ký: `~/Library/Logs/LoopRetouch.log`.

## Bắt đầu (đừng đọc cả code – file lõi ~4000 dòng)
1. Chạy `python3 docs/so/so.py tt` (việc dở, Loop có chạy, gói nâng cấp, lượt học). Người dùng gõ `/lr …` hoặc nói "lr …", "tiếp tục Loop" → làm theo `.claude/skills/lr/SKILL.md`.
2. `python3 docs/so/so.py` → chọn mã; `python3 docs/so/so.py EVO` → neo code + 3 lần chỉnh gần nhất; `… tim "từ khoá"`.
3. Chỉ mở đúng hàm trong "neo". Tài liệu dài trong `docs/*.md` chỉ mở khi cần.

Mã: EVO học từ Evoto · RAW giải mã / ống kính · MAU bảng màu · BDO bản đồ sáng tối · CDG chân dung · DAM da · MNA mặt nạ / Vision · XUA xuất · PHN phiên / dự án / giao diện · AIT AI tự chỉnh

## Mỗi lần sửa – bắt buộc
1. TRƯỚC: `python3 docs/so/so.py mo EVO "định làm gì | file"`.
2. Gắn `# [EVO-04]` cạnh chỗ sửa quan trọng (grep ra ngay), số do lệnh `ghi` cấp.
3. SAU: `python3 docs/so/so.py ghi EVO "việc | vì sao | file: hàm | đã thử | chưa xong"`, `so.py dong EVO`, `so.py kiem`.
   Ghi cả cách đã thử THẤT BẠI. Không ghi điều chưa kiểm chứng như đã xong.

## Luật của người dùng
- Loop đang chạy / đang học: KHÔNG sửa file trong `loop_retouch/`, không bấm Evoto; làm trên bản sao rồi đóng gói.
- GFPGAN mặc định TẮT, chỉ gợi ý. Không tự đoán giờ máy ảnh. Kiểm điều kiện trước khi áp hàng loạt.
- Không commit / push / xoá dữ liệu khi chưa được bảo. Không ghi đè ảnh gốc.
- Kiểm thử: `~/.venvs/loop-retouch/bin/python loop_retouch/tests/kiem_tra_loop_retouch.py` (52 mục, dùng dữ liệu tạm).
